from pathlib import Path

import pytest

from harfiyen.constraints import REGISTRY, check
from harfiyen.ifeval_tr import load_rows, parse_row, score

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
