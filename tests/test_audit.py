import json

import pytest

from harfiyen.audit import main, sample, tally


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
