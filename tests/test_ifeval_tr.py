import json
from pathlib import Path

import pytest

from harfiyen.constraints import REGISTRY, check
from harfiyen.gates import sha256_file
from harfiyen.ifeval_tr import load_responses, load_rows, main, parse_row, score, unique_keys

DATA = Path(__file__).resolve().parents[1] / "data" / "ifeval_tr.jsonl"
needs_data = pytest.mark.skipif(
    not DATA.exists(), reason="data/ifeval_tr.jsonl yok: python scripts/fetch_ifeval_tr.py"
)


def _row(key, ids, kws, prompt="p"):
    return {"key": key, "prompt": prompt, "instruction_id_list": ids, "kwargs": kws}


def test_parse_row_accepts_string_literals_and_drops_none():
    raw = {
        "key": 7,
        "prompt": "p",
        "instruction_id_list": "['punctuation:no_comma', 'length_constraints:number_words']",
        "kwargs": "[{'num_words': None}, {'relation': 'at least', 'num_words': 3}]",
    }
    row = parse_row(raw)
    assert row["key"] == "7"
    assert row["instruction_id_list"] == ["punctuation:no_comma", "length_constraints:number_words"]
    assert row["kwargs"] == [{}, {"relation": "at least", "num_words": 3}]


def test_parse_row_rejects_length_mismatch():
    raw = {"key": 1, "prompt": "p", "instruction_id_list": ["punctuation:no_comma"], "kwargs": []}
    with pytest.raises(ValueError):
        parse_row(raw)


def test_unique_keys_disambiguates_repeats_in_order():
    assert unique_keys(["1", "2", "1", "3", "1"]) == ["1", "2", "1#2", "3", "1#3"]


def test_rows_and_responses_with_duplicate_keys_stay_paired(tmp_path):
    data = tmp_path / "data.jsonl"
    rows = [
        {"key": "7", "prompt": "a", "instruction_id_list": ["punctuation:no_comma"], "kwargs": [{}]},
        {"key": "7", "prompt": "b", "instruction_id_list": ["punctuation:no_comma"], "kwargs": [{}]},
    ]
    data.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    resp = tmp_path / "resp.jsonl"
    resp.write_text('{"key": "7", "response": "x, y"}\n{"key": "7", "response": "x y"}\n', encoding="utf-8")
    loaded = load_rows(data)
    assert [r["key"] for r in loaded] == ["7", "7#2"]
    rep = score(loaded, load_responses(resp))
    assert rep.prompt_strict_flags == [False, True]  # her istek kendi cevabıyla puanlanır


def test_score_small_example():
    rows = [
        _row(
            "1",
            ["punctuation:no_comma", "length_constraints:number_words"],
            [{}, {"relation": "at least", "num_words": 3}],
        ),
        _row("2", ["punctuation:no_comma"], [{}]),
    ]
    rep = score(rows, {"1": "bir iki üç", "2": "a, b"})
    assert (rep.n_prompts, rep.n_instructions) == (2, 3)
    assert rep.prompt_strict == 0.5
    assert rep.instruction_strict == pytest.approx(2 / 3)
    assert rep.by_id["punctuation:no_comma"]["strict"] == 0.5
    assert rep.prompt_keys == ["1", "2"]
    assert rep.prompt_strict_flags == [True, False]


def test_loose_ignores_first_line():
    rows = [_row("1", ["punctuation:no_comma"], [{}])]
    rep = score(rows, {"1": "Tamam, işte cevap:\nbir iki üç"})
    assert rep.prompt_strict == 0.0
    assert rep.prompt_loose == 1.0


def test_loose_ignores_asterisks():
    rows = [_row("1", ["change_case:turkish_lowercase"], [{}])]
    rep = score(rows, {"1": "**bu** cevap küçük harf"})
    assert rep.prompt_strict == 1.0  # '*' büyük/küçük harf değil
    rows = [_row("1", ["detectable_format:number_bullet_lists"], [{"num_bullets": 1}])]
    rep = score(rows, {"1": "* madde"})
    assert rep.prompt_strict == 1.0


def test_empty_response_fails_every_instruction():
    rows = [_row("1", ["punctuation:no_comma"], [{}])]
    rep = score(rows, {"1": "   "})
    assert rep.prompt_strict == 0.0 and rep.prompt_loose == 0.0


def test_missing_response_is_an_error():
    with pytest.raises(KeyError):
        score([_row("1", ["punctuation:no_comma"], [{}])], {})


@needs_data
def test_dataset_has_350_rows_and_only_registered_rules():
    rows = load_rows(DATA)
    ids = {i for r in rows for i in r["instruction_id_list"]}
    assert len(rows) == 350
    keys = [r["key"] for r in rows]
    assert len(set(keys)) == 350  # tekrar eden dört anahtar ayrıldı
    assert {"1220#2", "1287#2", "5050#2", "5084#2"} <= set(keys)
    assert ids <= set(REGISTRY), ids - set(REGISTRY)
    assert ids == set(REGISTRY)  # 24 kuralın hepsi veri setinde geçiyor


@needs_data
def test_dataset_kwargs_match_declared_args():
    for row in load_rows(DATA):
        for cid, kw in zip(row["instruction_id_list"], row["kwargs"]):
            assert set(kw) == set(REGISTRY[cid].args), (row["key"], cid, kw)


@needs_data
def test_constrained_response_prompts_list_the_three_options():
    for row in load_rows(DATA):
        if "detectable_format:constrained_response" in row["instruction_id_list"]:
            for option in ("Cevabım evet.", "Cevabım hayır.", "Cevabım belki."):
                assert option in row["prompt"], row["key"]


@needs_data
@pytest.mark.parametrize("mode", ["tr", "naive"])
def test_every_dataset_instruction_runs_without_error(mode):
    response = "Merhaba dünya. Bu, bir deneme cevabıdır.\n\nİkinci paragraf [adres] *vurgu*"
    for row in load_rows(DATA):
        for cid, kw in zip(row["instruction_id_list"], row["kwargs"]):
            assert isinstance(check(cid, response, kw, mode=mode), bool)


# --- Komut satırı: kilit, günlük ve veri özeti ---------------------------------


def _setup_cli(root, *, digest=None, locked=False):
    root.mkdir(parents=True, exist_ok=True)
    data = root / "data.jsonl"
    rows = [
        {"key": "1", "prompt": "p", "instruction_id_list": ["punctuation:no_comma"], "kwargs": [{}]},
        {"key": "2", "prompt": "p", "instruction_id_list": ["punctuation:no_comma"], "kwargs": [{}]},
    ]
    data.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    responses = root / "cevaplar.jsonl"
    responses.write_text('{"key": "1", "response": "a b"}\n{"key": "2", "response": "a, b"}\n', encoding="utf-8")
    criteria = {
        "version": "test",
        "locked": locked,
        "final_only_tests": ["ifeval_tr"],
        "exclude_keys": {"ifeval_tr": ["2"]},
        "data_sha256": {"ifeval_tr": digest or sha256_file(data)},
    }
    criteria_path = root / "gates.json"
    criteria_path.write_text(json.dumps(criteria), encoding="utf-8")
    results = root / "results"
    args = [
        "--data", str(data), "--responses", str(responses),
        "--criteria", str(criteria_path), "--results-root", str(results),
    ]
    return args, results


def _make_run(results, name, condition):
    d = results / name
    d.mkdir(parents=True)
    (d / "meta.json").write_text(json.dumps({"condition": condition, "model": "m", "seed": None}), encoding="utf-8")
    return d


def _log(results):
    path = results / "test_erisim_gunlugu.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_cli_final_test_needs_run_or_adhoc(tmp_path):
    args, results = _setup_cli(tmp_path)
    assert main(args) == 2
    assert _log(results) == []


def test_cli_adhoc_scoring_prints_primary_score_and_is_logged(tmp_path, capsys):
    args, results = _setup_cli(tmp_path)
    assert main(args + ["--adhoc"]) == 0
    out = capsys.readouterr().out
    assert "strict (tümü): 0.500" in out
    assert "(1 istek, birincil): 1.000" in out
    log = _log(results)
    assert len(log) == 1 and log[0]["kind"] == "puanlama" and log[0]["adhoc"] is True


def test_cli_a0_run_writes_report_into_run_dir(tmp_path):
    args, results = _setup_cli(tmp_path)
    run = _make_run(results, "a0", "A0")
    assert main(args + ["--run", str(run)]) == 0
    report = json.loads((run / "ifeval_tr.report.json").read_text(encoding="utf-8"))
    assert report["prompt_keys"] == ["1", "2"]
    assert _log(results)[0]["condition"] == "A0"


def test_cli_trained_run_needs_final_and_lock(tmp_path):
    args, results = _setup_cli(tmp_path / "kilitsiz")
    run = _make_run(results, "b2-s0", "B2")
    assert main(args + ["--run", str(run)]) == 2
    assert main(args + ["--run", str(run), "--final"]) == 2
    assert not (run / "ifeval_tr.report.json").exists()
    args, results = _setup_cli(tmp_path / "kilitli", locked=True)
    run = _make_run(results, "b2-s0", "B2")
    assert main(args + ["--run", str(run), "--final"]) == 0


def test_cli_refuses_changed_data(tmp_path):
    args, _results = _setup_cli(tmp_path, digest="0" * 64)
    assert main(args + ["--adhoc"]) == 2
