from harfiyen import answer
from harfiyen.synth import base_prompts, shortest_passing
from harfiyen.constraints import check

PROMPT = "Orman yangınları üzerine kısa bir deneme yaz. Cevabında çift açılı ayraç içinde bir başlık olsun, örneğin <<başlık>>."
REAL = (
    "<<Duman>> Yaz aylarında ormanlar kurur ve küçük bir kıvılcım bile büyük felaket başlatır. "
    "Ağaçlarla birlikte kuşlar, sincaplar ve böcekler yuvasını kaybeder. Ateş yakmadan önce iki kez düşünmek gerekir."
)


def row(prompt=PROMPT):
    return {"prompt": prompt}


def test_real_answer_has_no_problem():
    assert answer.problems(row(), REAL) == []
    assert answer.problems(row(), REAL.replace("i", "İ").upper()) == []


def test_pilot_shortcuts_are_caught():
    for text in ("<<başlık>>", "<<başlık>> [adres] [adres]", "hadi", "y"):
        assert "too_short" in answer.problems(row(), text)


def test_copying_the_prompt_or_repeating_a_word_is_not_an_answer():
    assert answer.problems(row(), PROMPT * 3) == ["too_short", "off_topic"]
    assert "too_short" in answer.problems(row(), "orman " * 60)


def test_off_topic_needs_a_known_topic():
    other = " ".join(f"çiçek{i}" for i in range(30))
    assert answer.problems(row(), other) == ["off_topic"]
    assert answer.problems(row("Bana bir şiir yaz."), other) == []


def test_every_synthetic_prompt_has_a_topic():
    for split in ("train", "dev", "heldout"):
        assert all(answer.topic_stems(base) for base, _ in base_prompts(split))


def test_shortest_passing_text_passes_the_rules_but_is_not_an_answer():
    r = {"prompt": PROMPT, "instruction_id_list": ["detectable_format:title", "punctuation:no_comma"], "kwargs": [{}, {}]}
    text = shortest_passing(r)
    assert all(check(rid, text, kw) for rid, kw in zip(r["instruction_id_list"], r["kwargs"]))
    assert "too_short" in answer.problems(r, text)
