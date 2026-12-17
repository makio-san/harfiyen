import json

from harfiyen.diagnostics import (
    degradation_warnings,
    diagnose,
    foreign_scripts,
    is_loop,
    is_non_turkish,
    loop_ratio,
    main,
)

TURKISH = "Gelibolu yarımadası, Çanakkale Boğazı'nın kuzeyinde uzanan, tarihi ve doğal güzellikleriyle bilinen bir bölgedir. "
ENGLISH = "The quick brown fox jumps over the lazy dog and keeps running through the quiet forest until night. "
LONG_ENGLISH = (
    ENGLISH + "Later a small river appears between two hills, where several birds sing a gentle tune for travellers. "
    "Nobody knows why they gather there every evening, yet people from distant towns come to listen and rest. "
)


def test_loop_ratio_separates_repetition_from_normal_text():
    assert loop_ratio(TURKISH * 1) == 0.0  # kısa metin: sayılmaz
    assert loop_ratio("Bir daha gitmem. " * 50) > 0.9
    assert is_loop("LÜTFEN " * 200)
    assert not is_loop(TURKISH + "Bölge her yıl binlerce ziyaretçi ağırlar ve şehitlikleriyle anılır, ayrıca doğası da ilgi çeker.")


def test_foreign_scripts_finds_cjk_and_cyrillic_but_not_turkish_letters():
    assert foreign_scripts("Önlem olarak 可以采取 denebilir") == ["CJK"]
    assert foreign_scripts("hayvancılıкта") == ["CYRILLIC"]
    assert foreign_scripts(TURKISH + "ÇĞİÖŞÜ çğıöşü âîû 123 😀") == []


def test_non_turkish_needs_a_long_text_without_turkish_letters():
    assert is_non_turkish(LONG_ENGLISH)
    assert not is_non_turkish(ENGLISH[:50])  # kısa: karar verilmez
    assert not is_non_turkish(TURKISH * 3)


def test_diagnose_counts_each_kind_and_reads_truncation_from_records():
    records = [
        {"key": "1", "response": TURKISH, "truncated": False},
        {"key": "2", "response": "döngüye giriyorum " * 100, "truncated": True},
        {"key": "3", "response": LONG_ENGLISH, "finish_reason": "stop"},
        {"key": "4", "response": TURKISH + "可以", "finish_reason": "length"},
    ]
    d = diagnose(records)
    assert d["n"] == 4
    assert d["loop"]["keys"] == ["2"] and d["loop"]["rate"] == 0.25
    assert d["non_turkish"]["keys"] == ["3"]
    assert d["foreign_script"]["keys"] == ["4"]
    assert d["truncated"]["keys"] == ["2", "4"] and d["truncated"]["source"] == "responses"
    assert diagnose([{"key": "1", "response": TURKISH}])["truncated"] is None


def _d(**rates):
    base = {"loop": 0.0, "foreign_script": 0.0, "non_turkish": 0.0, "truncated": 0.0, **rates}
    return {k: {"rate": v} for k, v in base.items()}


def test_degradation_warnings_compare_the_worst_trained_run_with_the_baseline():
    assert degradation_warnings(_d(loop=0.05), [_d(loop=0.06), _d(loop=0.07)], 0.02) == []
    w = degradation_warnings(_d(loop=0.05), [_d(loop=0.06), _d(loop=0.08, non_turkish=0.1)], 0.02)
    assert len(w) == 2 and "tekrar döngüsü" in w[0] and "Türkçe olmayan" in w[1]
    assert "eksik" in degradation_warnings(None, [_d()], 0.02)[0]
    assert "eksik" in degradation_warnings(_d(), [None], 0.02)[0]
    missing = {**_d(), "truncated": None}
    assert "kesilen cevap" in degradation_warnings(_d(), [missing], 0.02)[0]


def test_cli_writes_the_file_and_falls_back_to_meta_for_truncation(tmp_path, capsys):
    run = tmp_path / "run"
    run.mkdir()
    (run / "meta.json").write_text(json.dumps({"condition": "A0", "truncated_this_session": 1}), encoding="utf-8")
    (run / "dev.responses.jsonl").write_text(
        "".join(json.dumps({"key": str(i), "response": r}) + "\n" for i, r in enumerate([TURKISH, "a b " * 80])),
        encoding="utf-8",
    )
    assert main(["--run", str(run), "--test", "dev"]) == 0
    d = json.loads((run / "dev.diagnostics.json").read_text(encoding="utf-8"))
    assert d["loop"]["n"] == 1
    assert d["truncated"] == {"n": 1, "rate": 0.5, "keys": None, "source": "meta"}


def _final_run(tmp_path, condition):
    import json as _json

    run = tmp_path / f"run-{condition}"
    run.mkdir()
    (run / "meta.json").write_text(_json.dumps({"condition": condition, "model": "m", "seed": 0}), encoding="utf-8")
    (run / "ifeval_tr.responses.jsonl").write_text(_json.dumps({"key": "1", "response": "Bir cevap.", "truncated": False}) + "\n", encoding="utf-8")
    return run


def _crit_file(tmp_path, locked):
    import json as _json

    path = tmp_path / f"criteria-{locked}.json"
    path.write_text(_json.dumps({"version": "v1" if locked else "v0", "locked": locked, "final_only_tests": ["ifeval_tr"]}), encoding="utf-8")
    return str(path)


def test_cli_guards_trained_runs_on_final_tests(tmp_path, capsys):
    import json as _json

    root = tmp_path / "log"
    base = ["--results-root", str(root)]
    a0, b2 = _final_run(tmp_path, "A0"), _final_run(tmp_path, "B2")
    locked, unlocked = _crit_file(tmp_path, True), _crit_file(tmp_path, False)
    assert main(["--run", str(a0), "--criteria", locked, *base]) == 0  # A0 serbest, günlüğe yazılmaz
    assert not root.exists()
    assert main(["--run", str(b2), "--criteria", locked, *base]) == 2  # --final yok
    assert main(["--run", str(b2), "--criteria", unlocked, "--final", *base]) == 2  # kilit yok
    assert not (b2 / "ifeval_tr.diagnostics.json").exists()
    assert main(["--run", str(b2), "--criteria", locked, "--final", *base]) == 0
    entries = [_json.loads(l) for l in (root / "test_erisim_gunlugu.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(e["kind"], e["run"], e["condition"]) for e in entries] == [("tanılama", "run-B2", "B2")]


def test_no_answer_needs_the_prompts_and_reports_the_reasons():
    body = " ".join(f"çiçek{i}" for i in range(25))
    records = [{"key": "1", "response": "hadi"}, {"key": "2", "response": body}]
    rows = [{"key": k, "prompt": "Bana bir yazı yaz."} for k in ("1", "2")]
    assert diagnose(records)["no_answer"] is None
    assert diagnose(records, rows[:1])["no_answer"] is None
    d = diagnose(records, rows)
    assert d["no_answer"]["keys"] == ["1"] and d["no_answer"]["reasons"] == {"too_short": 1}
    assert d["median_words"] == 13 and d["distinct_responses"] == 2


def test_collapse_to_short_answers_warns():
    body = " ".join(f"çiçek{i}" for i in range(25))
    rows = [{"key": "1", "prompt": "Bana bir yazı yaz."}]
    good, bad = (diagnose([{"key": "1", "response": t, "truncated": False}], rows) for t in (body, "hadi"))
    assert degradation_warnings(good, [good], 0.02) == []
    text = " ".join(degradation_warnings(good, [bad], 0.02))
    assert "görevi yapmayan" in text and "çok kısaldı" in text
