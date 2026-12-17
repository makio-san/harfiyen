import json
from pathlib import Path

import pytest

from harfiyen.gates import (
    FAIL,
    KINDS,
    NO_DATA,
    NO_EVIDENCE,
    PASS,
    TOO_FEW,
    TOO_FEW_SAMPLES,
    WORSE,
    GateError,
    check_data,
    compare,
    guard_scoring,
    load_criteria,
    sha256_file,
    status,
)

DATA = Path(__file__).resolve().parents[1] / "data" / "ifeval_tr.jsonl"


def _criteria(locked=False):
    return {
        "version": "test",
        "locked": locked,
        "locked_at": None,
        "alpha": 0.05,
        "n_boot": 2000,
        "bootstrap_seed": 0,
        "seeds_required": 3,
        "exclude_keys": {"dev": ["1000"]},
        "final_only_tests": ["ifeval_tr"],
        "free_point_baselines": {"dev": {"short": 0.1, "echo": 0.3}},
        "free_point_margin": 0.10,
        "gates": {
            "gain": {"kind": "paired_gain", "test": "dev", "min_mean_diff": 0.05,
                     "base_condition": "A0", "trained_condition": "*"},
            "final_gain": {"kind": "paired_gain", "test": "ifeval_tr", "min_mean_diff": 0.05,
                           "base_condition": "A0", "trained_condition": "*"},
            "rl_over_rft": {"kind": "paired_gain", "test": "dev", "min_mean_diff": 0.0,
                            "base_condition": "A1", "trained_condition": "B2", "finding": True},
            "knowledge_loss": {"kind": "max_drop", "file": "cetvel.json", "field": "mean", "max_drop": 0.03,
                               "base_condition": "A0", "trained_condition": "*"},
            "human_audit": {"kind": "min_ratio", "file": "audit.json", "num": "agree", "den": "n",
                            "min_ratio": 0.95, "min_den": 100, "trained_condition": "*"},
        },
    }


def _run(tmp_path, name, condition, flags, test="dev", seed=None, extra=None):
    d = tmp_path / name
    d.mkdir()
    (d / "meta.json").write_text(json.dumps({"condition": condition, "model": "m", "seed": seed}), encoding="utf-8")
    keys = [str(1000 + i) for i in range(len(flags))]
    report = {"prompt_keys": keys, "prompt_strict_flags": flags}
    (d / f"{test}.report.json").write_text(json.dumps(report), encoding="utf-8")
    files = {f"{test}.diagnostics.json": _diag()}
    files.update(extra or {})
    for filename, content in files.items():
        if content is None:
            continue
        (d / filename).write_text(json.dumps(content), encoding="utf-8")
    return d


def _diag(loop=0.0, foreign=0.0, non_tr=0.0, truncated=0.0):
    rates = {"loop": loop, "foreign_script": foreign, "non_turkish": non_tr, "truncated": truncated}
    return {"n": 100, **{k: {"n": round(v * 100), "rate": v, "keys": []} for k, v in rates.items()}}


def _by_gate(results):
    return {r.gate: r for r in results}


def test_clear_gain_with_three_seeds_passes(tmp_path):
    base = _run(tmp_path, "a0", "A0", [0] * 100)
    trained = [_run(tmp_path, f"b2-s{i}", "B2", [1] * 60 + [0] * 40, seed=i) for i in range(3)]
    res = _by_gate(compare("dev", [base], trained, criteria=_criteria(), results_root=tmp_path))
    assert res["gain"].status == PASS
    assert res["gain"].warnings == []
    assert res["knowledge_loss"].status == NO_DATA
    assert res["human_audit"].status == NO_DATA
    assert "rl_over_rft" not in res  # taban A1 değil
    assert "final_gain" not in res  # başka test


def test_one_seed_is_too_few(tmp_path):
    base = _run(tmp_path, "a0", "A0", [0] * 100)
    trained = [_run(tmp_path, "b2-s0", "B2", [1] * 60 + [0] * 40, seed=0)]
    res = _by_gate(compare("dev", [base], trained, criteria=_criteria(), results_root=tmp_path))
    assert res["gain"].status == TOO_FEW


def test_no_difference_is_no_evidence(tmp_path):
    flags = [1, 0] * 50
    base = _run(tmp_path, "a0", "A0", flags)
    trained = [_run(tmp_path, f"b2-s{i}", "B2", flags, seed=i) for i in range(3)]
    res = _by_gate(compare("dev", [base], trained, criteria=_criteria(), results_root=tmp_path))
    assert res["gain"].status == NO_EVIDENCE


def test_small_gain_below_threshold_is_no_evidence(tmp_path):
    base = _run(tmp_path, "a0", "A0", [0] * 100)
    trained = [_run(tmp_path, f"b2-s{i}", "B2", [0] + [1] * 3 + [0] * 96, seed=i) for i in range(3)]
    res = _by_gate(compare("dev", [base], trained, criteria=_criteria(), results_root=tmp_path))
    assert res["gain"].numbers["mean_diff"] == pytest.approx(3 / 99)
    assert res["gain"].status == NO_EVIDENCE


def test_clear_drop_is_worse(tmp_path):
    base = _run(tmp_path, "a0", "A0", [1] * 100)
    trained = [_run(tmp_path, f"b2-s{i}", "B2", [0] * 100, seed=i) for i in range(3)]
    res = _by_gate(compare("dev", [base], trained, criteria=_criteria(), results_root=tmp_path))
    assert res["gain"].status == WORSE


def test_known_bad_keys_are_excluded(tmp_path):
    base = _run(tmp_path, "a0", "A0", [0] * 100)
    trained = [_run(tmp_path, f"b2-s{i}", "B2", [1] * 100, seed=i) for i in range(3)]
    res = _by_gate(compare("dev", [base], trained, criteria=_criteria(), results_root=tmp_path))
    assert res["gain"].numbers["n_prompts"] == 99
    assert res["gain"].numbers["excluded_keys"] == ["1000"]


def test_score_near_free_point_baseline_warns(tmp_path):
    base = _run(tmp_path, "a0", "A0", [0] * 100)
    trained = [_run(tmp_path, f"b2-s{i}", "B2", [0] + [1] * 35 + [0] * 64, seed=i) for i in range(3)]
    res = _by_gate(compare("dev", [base], trained, criteria=_criteria(), results_root=tmp_path))
    assert res["gain"].status == PASS
    assert len(res["gain"].warnings) == 1


def test_more_loops_or_truncation_than_the_baseline_warns(tmp_path):
    criteria = {**_criteria(), "degradation_margin": 0.02}
    flags = [1] * 60 + [0] * 40
    base = _run(tmp_path, "a0", "A0", [0] * 100, extra={"dev.diagnostics.json": _diag(loop=0.05, truncated=0.16)})
    worse = [
        _run(tmp_path, f"b2-s{i}", "B2", flags, seed=i,
             extra={"dev.diagnostics.json": _diag(loop=0.05 + 0.1 * (i == 2), truncated=0.17)})
        for i in range(3)
    ]
    res = _by_gate(compare("dev", [base], worse, criteria=criteria, results_root=tmp_path))
    assert res["gain"].status == PASS  # uyarı durumu değiştirmez
    assert len(res["gain"].warnings) == 1 and "tekrar döngüsü" in res["gain"].warnings[0]


def test_missing_diagnostics_warns(tmp_path):
    base = _run(tmp_path, "a0", "A0", [0] * 100)
    trained = [
        _run(tmp_path, f"b2-s{i}", "B2", [1] * 60 + [0] * 40, seed=i, extra={"dev.diagnostics.json": None})
        for i in range(3)
    ]
    res = _by_gate(compare("dev", [base], trained, criteria=_criteria(), results_root=tmp_path))
    assert len(res["gain"].warnings) == 1 and "eksik" in res["gain"].warnings[0]


def test_final_test_needs_flag_and_lock_and_is_logged(tmp_path):
    base = _run(tmp_path, "a0", "A0", [0] * 100, test="ifeval_tr")
    trained = [_run(tmp_path, f"b2-s{i}", "B2", [1] * 100, test="ifeval_tr", seed=i) for i in range(3)]
    log = tmp_path / "test_erisim_gunlugu.jsonl"
    with pytest.raises(GateError):
        compare("ifeval_tr", [base], trained, criteria=_criteria(locked=True), results_root=tmp_path)
    with pytest.raises(GateError):
        compare("ifeval_tr", [base], trained, final=True, criteria=_criteria(locked=False), results_root=tmp_path)
    assert not log.exists()
    res = _by_gate(compare("ifeval_tr", [base], trained, final=True, criteria=_criteria(locked=True), results_root=tmp_path))
    assert res["final_gain"].status == PASS
    entries = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    assert len(entries) == 1
    assert entries[0]["test"] == "ifeval_tr" and entries[0]["kind"] == "karşılaştırma"


def test_dev_comparisons_are_not_logged(tmp_path):
    base = _run(tmp_path, "a0", "A0", [0] * 100)
    trained = [_run(tmp_path, "b2-s0", "B2", [1] * 100, seed=0)]
    compare("dev", [base], trained, criteria=_criteria(), results_root=tmp_path)
    assert not (tmp_path / "test_erisim_gunlugu.jsonl").exists()


def test_rl_over_rft_runs_only_for_a1_vs_b2(tmp_path):
    a1 = [_run(tmp_path, f"a1-s{i}", "A1", [1] * 50 + [0] * 50, seed=i) for i in range(3)]
    b2 = [_run(tmp_path, f"b2-s{i}", "B2", [1] * 70 + [0] * 30, seed=i) for i in range(3)]
    res = _by_gate(compare("dev", a1, b2, criteria=_criteria(), results_root=tmp_path))
    assert "gain" not in res  # taban A0 değil
    assert res["rl_over_rft"].finding is True
    assert res["rl_over_rft"].status == PASS


def test_knowledge_loss_and_audit(tmp_path):
    base = _run(tmp_path, "a0", "A0", [0] * 10, extra={"cetvel.json": {"mean": 0.60}})
    trained = [
        _run(tmp_path, f"b2-s{i}", "B2", [0] * 10, seed=i,
             extra={"cetvel.json": {"mean": 0.56}, "audit.json": {"n": 100, "agree": 96}})
        for i in range(3)
    ]
    res = _by_gate(compare("dev", [base], trained, criteria=_criteria(), results_root=tmp_path))
    assert res["knowledge_loss"].status == WORSE  # 0.04 > 0.03
    assert res["human_audit"].status == PASS


def test_knowledge_loss_warns_when_measured_in_different_setups(tmp_path):
    criteria = _criteria()
    criteria["gates"]["knowledge_loss"]["same_fields"] = ["device", "dtype"]
    base = _run(tmp_path, "a0", "A0", [0] * 10, extra={"cetvel.json": {"mean": 0.6, "device": "mps", "dtype": "bf16"}})
    same = _run(tmp_path, "b2-s0", "B2", [1] * 10, seed=0, extra={"cetvel.json": {"mean": 0.6, "device": "mps", "dtype": "bf16"}})
    other = _run(tmp_path, "b2-s1", "B2", [1] * 10, seed=1, extra={"cetvel.json": {"mean": 0.6, "device": "cuda", "dtype": "bf16"}})
    assert _by_gate(compare("dev", [base], [same], criteria=criteria, results_root=tmp_path))["knowledge_loss"].warnings == []
    w = _by_gate(compare("dev", [base], [same, other], criteria=criteria, results_root=tmp_path))["knowledge_loss"].warnings
    assert len(w) == 1 and "'device'" in w[0]


def test_low_audit_agreement_fails(tmp_path):
    base = _run(tmp_path, "a0", "A0", [0] * 10)
    trained = [_run(tmp_path, "b2-s0", "B2", [0] * 10, seed=0, extra={"audit.json": {"n": 100, "agree": 90}})]
    res = _by_gate(compare("dev", [base], trained, criteria=_criteria(), results_root=tmp_path))
    assert res["human_audit"].status == FAIL


def test_audit_with_too_few_rules_is_flagged(tmp_path):
    base = _run(tmp_path, "a0", "A0", [0] * 10)
    trained = [_run(tmp_path, "b2-s0", "B2", [0] * 10, seed=0, extra={"audit.json": {"n": 50, "agree": 50}})]
    res = _by_gate(compare("dev", [base], trained, criteria=_criteria(), results_root=tmp_path))
    assert res["human_audit"].status == TOO_FEW_SAMPLES


def test_missing_meta_and_mismatched_prompts_raise(tmp_path):
    (tmp_path / "bos").mkdir()
    base = _run(tmp_path, "a0", "A0", [0] * 100)
    with pytest.raises(GateError):
        compare("dev", [base], [tmp_path / "bos"], criteria=_criteria(), results_root=tmp_path)
    short = _run(tmp_path, "b2-s0", "B2", [1] * 50, seed=0)
    with pytest.raises(GateError):
        compare("dev", [base], [short], criteria=_criteria(), results_root=tmp_path)


def test_guard_scoring_allows_a0_and_blocks_trained_runs_until_final_and_lock(tmp_path):
    a0 = _run(tmp_path, "a0", "A0", [0] * 10, test="ifeval_tr")
    b2 = _run(tmp_path, "b2-s0", "B2", [0] * 10, test="ifeval_tr", seed=0)
    assert guard_scoring("ifeval_tr", a0, False, _criteria()).condition == "A0"
    assert guard_scoring("ifeval_tr", None, False, _criteria()) is None
    with pytest.raises(GateError):
        guard_scoring("ifeval_tr", b2, False, _criteria(locked=True))
    with pytest.raises(GateError):
        guard_scoring("ifeval_tr", b2, True, _criteria(locked=False))
    assert guard_scoring("ifeval_tr", b2, True, _criteria(locked=True)).condition == "B2"
    assert guard_scoring("dev", b2, False, _criteria()).condition == "B2"  # dev serbest


def test_check_data_detects_changed_files(tmp_path):
    f = tmp_path / "veri.jsonl"
    f.write_text("a\n", encoding="utf-8")
    digest = sha256_file(f)
    criteria = {"data_sha256": {"ifeval_tr": digest}}
    assert check_data("ifeval_tr", f, criteria) == digest
    f.write_text("b\n", encoding="utf-8")
    with pytest.raises(GateError):
        check_data("ifeval_tr", f, criteria)
    assert check_data("dev", f, criteria) == sha256_file(f)  # beklenen özet yoksa yalnızca hesaplar


def test_status_lists_runs_and_lock(tmp_path):
    _run(tmp_path, "a0", "A0", [0] * 10)
    text = status(_criteria(), tmp_path)
    assert "kilit: HAYIR" in text
    assert "a0: koşul A0" in text
    assert "bakış sayısı: 0" in text


def test_default_criteria_file_matches_the_written_criteria():
    c = load_criteria()
    assert c["locked"] is True and c["version"] == "v2" and len(c["locked_commit"]) == 40
    assert c["models"] == {"pilot": "Qwen/Qwen3.5-0.8B", "main": "Qwen/Qwen3.5-2B"}
    assert c["exclude_keys"]["ifeval_tr"] == ["1012", "1174", "1287", "1879", "2078", "2180", "2395", "3691", "5026", "5029", "5053", "5055", "5056", "5057", "5078", "5101", "5116"]
    assert c["data_sha256"]["ifeval_tr"].startswith("fb267a55")
    assert c["free_point_baselines"]["ifeval_tr"] == {"short": 0.111, "echo": 0.282, "n_prompts": 333}
    assert set(c["final_only_tests"]) == {"ifeval_tr", "heldout"}
    gates = c["gates"]
    assert all(g["kind"] in KINDS for g in gates.values())
    assert gates["ifeval_tr_gain"]["min_mean_diff"] == 0.05
    assert gates["heldout_gain"]["min_mean_diff"] == 0.05
    for test in ("ifeval_tr", "heldout"):
        assert gates[f"{test}_real_gain"] == {**gates[f"{test}_gain"], "kind": "paired_real_gain"}
        assert {f"{test}_gain", f"{test}_real_gain"} <= set(c["primary_claim"]["gates"])
    assert gates["knowledge_loss"]["max_drop"] == 0.03
    assert gates["human_audit"]["min_ratio"] == 0.95
    assert gates["human_audit"]["min_den"] == 100
    assert gates["rl_over_rft"]["finding"] is True
    assert c["seeds_required"] == 3


@pytest.mark.skipif(not DATA.exists(), reason="data/ifeval_tr.jsonl yok: python scripts/fetch_ifeval_tr.py")
def test_downloaded_data_matches_the_recorded_digest():
    assert sha256_file(DATA) == load_criteria()["data_sha256"]["ifeval_tr"]


def test_check_data_refuses_final_tests_without_a_recorded_digest(tmp_path):
    f = tmp_path / "veri.jsonl"
    f.write_text("{}\n", encoding="utf-8")
    criteria = {"data_sha256": {}, "final_only_tests": ["heldout"]}
    with pytest.raises(GateError):
        check_data("heldout", f, criteria)
    assert check_data("dev", f, criteria) == sha256_file(f)


def test_heldout_rule_types_are_six_known_types_from_different_families():
    from harfiyen.constraints import check

    types = load_criteria()["heldout"]["rule_types"]
    assert len(types) == 6 and len({t.split(":")[0] for t in types}) == 6
    kwargs = {
        "change_case:capital_word_frequency": {"capital_relation": "at least", "capital_frequency": 1},
        "detectable_content:postscript": {"postscript_marker": "Not:"},
        "detectable_format:number_bullet_lists": {"num_bullets": 1},
        "keywords:letter_frequency": {"let_relation": "at least", "letter": "a", "let_frequency": 1},
        "length_constraints:number_paragraphs": {"num_paragraphs": 1},
        "startend:end_checker": {"end_phrase": "son"},
    }
    for t in types:
        assert isinstance(check(t, "* BİR madde\n\nNot: son", kwargs[t], mode="tr"), bool)
    assert load_criteria()["heldout"]["min_prompts"] == 500


def test_environment_mismatch_warns_without_changing_the_decision(tmp_path):
    from harfiyen.gates import environment_warnings, generation_env, load_run

    flags_b, flags_t = [False] * 60 + [True] * 40, [True] * 100
    env = {"device": "cuda", "dtype": "torch.float32", "batch_size": 8}

    def with_env(d, top=None, per_test=None):
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        meta.update(top or {})
        if per_test:
            meta["tests"] = {"dev": per_test}
        (d / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
        return d

    base = with_env(_run(tmp_path, "a0", "A0", flags_b), top=env)
    same = [with_env(_run(tmp_path, f"b2-{s}", "B2", flags_t, seed=s), top={"device": "mps"}, per_test=env) for s in range(3)]
    crit = {**_criteria(), "generation_env": env}
    clean = _by_gate(compare("dev", [base], same, criteria=crit, results_root=tmp_path))["gain"]
    assert generation_env(load_run(same[0]), "dev") == env  # test başına kayıt önceliklidir
    assert not [w for w in clean.warnings if "ortam" in w or "farklı" in w]

    other = with_env(_run(tmp_path, "b2-x", "B2", flags_t, seed=9), top={**env, "dtype": "torch.bfloat16", "batch_size": 4})
    mixed = _by_gate(compare("dev", [base], [*same, other], criteria=crit, results_root=tmp_path))["gain"]
    assert mixed.status == clean.status
    text = " ".join(mixed.warnings)
    assert "b2-x" in text and "dtype" in text and "batch_size" in text
    assert environment_warnings("dev", [load_run(base)], [load_run(d) for d in same], crit) == []


def _write_no_answer(run, fake, n):
    data = {"n": n, "no_answer": {"n": len(fake), "rate": len(fake) / n, "keys": fake}}
    (run / "dev.diagnostics.json").write_text(json.dumps(data), encoding="utf-8")


def test_real_gain_does_not_count_passes_without_an_answer(tmp_path):
    n = 200
    criteria = _criteria()
    criteria["exclude_keys"] = {}
    criteria["gates"] = {
        "gain": criteria["gates"]["gain"],
        "real": {**criteria["gates"]["gain"], "kind": "paired_real_gain"},
    }
    base = _run(tmp_path, "a0", "A0", [i < 60 for i in range(n)])
    trained = [_run(tmp_path, f"b2-{s}", "B2", [i < 120 for i in range(n)], seed=s) for s in range(3)]

    def statuses():
        return {r.gate: r.status for r in compare("dev", [base], trained, criteria=criteria, results_root=tmp_path)}

    assert statuses() == {"gain": PASS, "real": NO_DATA}
    _write_no_answer(base, [], n)
    for run in trained:
        _write_no_answer(run, [], n)
    assert statuses() == {"gain": PASS, "real": PASS}
    for run in trained:  # kazanılan istekler yalnızca kuralı sağlayan metinlerden geliyor
        _write_no_answer(run, [str(1000 + i) for i in range(60, 120)], n)
    assert statuses() == {"gain": PASS, "real": NO_EVIDENCE}
