import json

import pytest

from harfiyen.audit import describe, main, page, sample, tally
from harfiyen.constraints import REGISTRY


def _rows(n):
    return [
        {"key": str(i), "prompt": f"p{i}", "instruction_id_list": ["punctuation:no_comma"], "kwargs": [{}]}
        for i in range(n)
    ]


def test_sample_is_deterministic_excludes_keys_and_hides_verdicts():
    rows = _rows(20)
    responses = {r["key"]: "a b" for r in rows}
    a = sample(rows, responses, n=5, seed=0, exclude={"3"})
    b = sample(list(reversed(rows)), responses, n=5, seed=0, exclude={"3"})
    assert a == b and len(a) == 5
    assert "3" not in {i["key"] for i in a}
    assert all(rule["human"] is None for i in a for rule in i["rules"])
    assert sample(rows, responses, n=5, seed=1, exclude=set()) != a


def test_tally_counts_agreement_and_lists_disagreements():
    sheet = [
        {"key": "1", "response": "a b", "rules": [{"id": "punctuation:no_comma", "kwargs": {}, "human": True}]},
        {"key": "2", "response": "a, b", "rules": [{"id": "punctuation:no_comma", "kwargs": {}, "human": True}]},
    ]
    result = tally(sheet)
    assert (result["n"], result["agree"], result["n_prompts"]) == (2, 1, 2)
    assert result["disagreements"] == [{"key": "2", "id": "punctuation:no_comma", "human": True, "code": False}]


def test_tally_refuses_unfilled_sheets():
    sheet = [{"key": "1", "response": "a", "rules": [{"id": "punctuation:no_comma", "kwargs": {}, "human": None}]}]
    with pytest.raises(ValueError):
        tally(sheet)


def test_cli_sample_then_tally(tmp_path, capsys):
    data = tmp_path / "data.jsonl"
    data.write_text("".join(json.dumps(r) + "\n" for r in _rows(6)), encoding="utf-8")
    run = tmp_path / "run"
    run.mkdir()
    (run / "ifeval_tr.responses.jsonl").write_text(
        "".join(json.dumps({"key": str(i), "response": "a, b" if i % 2 else "a b"}) + "\n" for i in range(6)),
        encoding="utf-8",
    )
    criteria = tmp_path / "gates.json"
    criteria.write_text(json.dumps({"exclude_keys": {"ifeval_tr": ["0"]}}), encoding="utf-8")
    args = ["--run", str(run), "--data", str(data), "--criteria", str(criteria), "--n", "4"]

    assert main(["sample"] + args) == 0
    assert main(["sample"] + args) == 2  # doldurulmuş sayfanın üzerine yazmaz
    assert main(["tally"] + args) == 2  # kararlar boş

    sheet_path = run / "audit_sheet.jsonl"
    items = [json.loads(l) for l in sheet_path.read_text(encoding="utf-8").splitlines()]
    assert len(items) == 4 and "0" not in {i["key"] for i in items}
    for item in items:
        item["rules"][0]["human"] = "," not in item["response"]
    sheet_path.write_text("".join(json.dumps(i) + "\n" for i in items), encoding="utf-8")

    assert main(["tally"] + args) == 0
    audit = json.loads((run / "audit.json").read_text(encoding="utf-8"))
    assert audit["n"] == 4 and audit["agree"] == 4 and audit["n_prompts"] == 4 and audit["seed"] == 0
    assert "labeler" not in audit

    assert main(["tally"] + args + ["--labeler", "iki model denetçi"]) == 0
    audit = json.loads((run / "audit.json").read_text(encoding="utf-8"))
    assert audit["labeler"] == "iki model denetçi"


def test_describe_covers_every_rule_type_found_in_the_data():
    from pathlib import Path

    from harfiyen.ifeval_tr import load_rows

    data = Path(__file__).resolve().parents[1] / "data" / "ifeval_tr.jsonl"
    if not data.exists():
        pytest.skip("veri indirilmemiş")
    seen = set()
    for row in load_rows(data):
        for cid, kw in zip(row["instruction_id_list"], row["kwargs"]):
            text = describe(cid, kw)
            assert text.endswith((".", "”")) and "None" not in text and " at " not in text and "less" not in text, (cid, kw, text)
            seen.add(cid)
    assert seen == set(REGISTRY)


def test_describe_spells_out_relations():
    kw = {"relation": "at least", "num_words": 300}
    assert describe("length_constraints:number_words", kw) == "Kelime sayısı en az 300 olmalı."
    assert "bilinmeyen:kural" in describe("bilinmeyen:kural", {})


def test_page_embeds_the_sheet_without_code_verdicts():
    sheet = [{"key": "1", "prompt": "p </script>", "response": "a, b",
              "rules": [{"id": "punctuation:no_comma", "kwargs": {}, "human": None}]}]
    html = page(sheet, "run-0")
    assert "Cevapta hiç virgül olmamalı." in html
    embedded = html.split('type="application/json">')[1].split("\n")[0]
    assert embedded.count("</script>") == 1 and embedded.endswith("</script>")
    assert json.loads(embedded[: -len("</script>")])[0]["prompt"] == "p </script>"
    assert '"code"' not in html and "harfiyen-audit-run-0" in html


def test_cli_page_and_tally_with_an_external_sheet(tmp_path):
    data = tmp_path / "data.jsonl"
    data.write_text("".join(json.dumps(r) + "\n" for r in _rows(4)), encoding="utf-8")
    run = tmp_path / "run"
    run.mkdir()
    (run / "ifeval_tr.responses.jsonl").write_text(
        "".join(json.dumps({"key": str(i), "response": "a b"}) + "\n" for i in range(4)), encoding="utf-8"
    )
    criteria = tmp_path / "gates.json"
    criteria.write_text(json.dumps({"exclude_keys": {}}), encoding="utf-8")
    args = ["--run", str(run), "--data", str(data), "--criteria", str(criteria), "--n", "3"]
    assert main(["sample"] + args) == 0
    assert main(["page"] + args + ["--out", str(tmp_path / "p" / "sayfa.html")]) == 0
    assert "Uymadı" in (tmp_path / "p" / "sayfa.html").read_text(encoding="utf-8")

    items = [json.loads(l) for l in (run / "audit_sheet.jsonl").read_text(encoding="utf-8").splitlines()]
    for item in items:
        item["rules"][0]["human"] = True
    filled = tmp_path / "indirilen.jsonl"
    filled.write_text("".join(json.dumps(i) + "\n" for i in items), encoding="utf-8")
    assert main(["tally"] + args + ["--sheet", str(filled)]) == 0
    assert json.loads((run / "audit.json").read_text(encoding="utf-8"))["agree"] == 3

    items[0]["response"] = "başka cevap"
    filled.write_text("".join(json.dumps(i) + "\n" for i in items), encoding="utf-8")
    assert main(["tally"] + args + ["--sheet", str(filled)]) == 2  # sayfa değiştirilmiş


def test_cli_guards_trained_runs_on_final_tests(tmp_path, capsys):
    data = tmp_path / "data.jsonl"
    data.write_text("".join(json.dumps(r) + "\n" for r in _rows(6)), encoding="utf-8")
    run = tmp_path / "b2"
    run.mkdir()
    (run / "meta.json").write_text(json.dumps({"condition": "B2", "model": "m", "seed": 0}), encoding="utf-8")
    (run / "ifeval_tr.responses.jsonl").write_text(
        "".join(json.dumps({"key": str(i), "response": "a b"}) + "\n" for i in range(6)), encoding="utf-8"
    )
    root = tmp_path / "log"

    def crit(locked):
        path = tmp_path / f"gates-{locked}.json"
        path.write_text(json.dumps({"version": "v1", "locked": locked, "final_only_tests": ["ifeval_tr"]}), encoding="utf-8")
        return str(path)

    args = ["--run", str(run), "--data", str(data), "--n", "4", "--results-root", str(root)]
    assert main(["sample", *args, "--criteria", crit(True)]) == 2  # --final yok
    assert main(["sample", *args, "--criteria", crit(False), "--final"]) == 2  # kilit yok
    assert not (run / "audit_sheet.jsonl").exists() and not root.exists()
    assert main(["sample", *args, "--criteria", crit(True), "--final"]) == 0
    entry = json.loads((root / "test_erisim_gunlugu.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert (entry["kind"], entry["run"], entry["condition"]) == ("denetim:sample", "b2", "B2")
