import json

import pytest

from harfiyen.cetvel import TASKS, build_prompt, load_items, normalize, pick, summarize

EXAM = {
    "id": "x1",
    "question": {"stem": " Hangisi? ", "choices": {"text": ["bir ", "iki", "üç", "dört"], "label": ["A", "B", "C", "D"]}},
    "answerKey": " C",
}


def test_normalize_exams_strips_text_and_drops_rows_with_a_bad_key():
    item = normalize("exams_tr", EXAM, 0)
    assert item == {"id": "exams_tr:x1", "task": "exams_tr", "context": "", "question": "Hangisi?",
                    "choices": ["bir", "iki", "üç", "dört"], "answer": 2}
    assert normalize("exams_tr", {**EXAM, "answerKey": "@"}, 0) is None


def test_normalize_belebele_and_xcopa():
    b = normalize("belebele_tr", {"flores_passage": "Metin.", "question": "Ne? ", "mc_answer1": "a", "mc_answer2": "b",
                                  "mc_answer3": "c", "mc_answer4": "d", "correct_answer_num": "4"}, 7)
    assert (b["id"], b["answer"], b["context"], len(b["choices"])) == ("belebele_tr:7", 3, "Metin.", 4)
    x = normalize("xcopa_tr", {"premise": "Yağmur yağdı.", "choice1": "Yer ıslandı.", "choice2": "Güneş açtı.",
                               "question": "effect", "label": 0, "idx": 3}, 0)
    assert (x["id"], x["answer"], x["question"]) == ("xcopa_tr:3", 0, "Bunun sonucu hangisidir?")
    assert "nedeni" in normalize("xcopa_tr", {"premise": "p", "choice1": "a", "choice2": "b",
                                              "question": "cause", "label": 1, "idx": 4}, 0)["question"]
    with pytest.raises(ValueError):
        normalize("başka", {}, 0)


def test_build_prompt_lists_lettered_choices_and_skips_empty_context():
    text = build_prompt(normalize("exams_tr", EXAM, 0))
    assert text.split("\n") == ["Soru: Hangisi?", "A) bir", "B) iki", "C) üç", "D) dört", "Yalnızca doğru seçeneğin harfini yaz."]
    assert build_prompt({"context": "Metin.", "question": "Ne?", "choices": ["a", "b"]}).startswith("Metin: Metin.\nSoru: Ne?")


def test_pick_ignores_letters_beyond_the_choices():
    assert pick([1.0, 2.0, 9.0, 9.0, 9.0], 2) == 1
    assert pick([3.0, 3.0, 1.0], 3) == 0  # eşitlikte ilki


def test_summarize_averages_tasks_equally_and_needs_every_prediction():
    items = [
        {"id": "a1", "task": "a", "choices": [1, 2], "answer": 0},
        {"id": "a2", "task": "a", "choices": [1, 2], "answer": 1},
        {"id": "b1", "task": "b", "choices": [1, 2, 3, 4], "answer": 3},
    ]
    s = summarize(items, {"a1": 0, "a2": 0, "b1": 3})
    assert s["tasks"]["a"]["acc"] == 0.5 and s["tasks"]["b"]["acc"] == 1.0
    assert s["mean"] == 0.75 and s["chance_mean"] == 0.375 and s["n"] == 3
    with pytest.raises(KeyError):
        summarize(items, {"a1": 0})


def test_load_items_reads_tasks_in_order(tmp_path):
    for t in TASKS:
        (tmp_path / f"{t}.jsonl").write_text(json.dumps({"id": t, "task": t}) + "\n", encoding="utf-8")
    assert [i["id"] for i in load_items(tmp_path)] == list(TASKS)
