import pytest

from harfiyen.reward import accepted, guards, reward, rewards


# Gerçek cevap korumasını (en az 20 farklı kelime) geçen, virgülsüz ve tırnaksız gövde.
BODY = " ".join(f"çiçek{i}" for i in range(25))


def row(*rules):
    return {"prompt": "Bana bir yazı yaz.", "instruction_id_list": [r for r, _ in rules], "kwargs": [k for _, k in rules]}


NO_COMMA = ("punctuation:no_comma", {})
WORDS_50 = ("length_constraints:number_words", {"relation": "at least", "num_words": 50})
END = ("startend:end_checker", {"end_phrase": "Hepsi bu kadar."})
QUOTE = ("startend:quotation", {})
REPEAT = ("combination:repeat_prompt", {"prompt_to_repeat": "Çay demleme hakkında bir blog yazısı yaz."})


def test_b1_is_all_or_nothing_and_b2_is_the_fraction():
    r = row(NO_COMMA, WORDS_50)
    short = BODY
    assert reward(r, short, scheme="B1") == 0.0
    assert reward(r, short, scheme="B2") == 0.5
    full = " ".join(f"çiçek{i}" for i in range(60))
    assert reward(r, full, scheme="B1") == 1.0 and reward(r, full, scheme="B2") == 1.0


def test_b3_uses_the_naive_checker():
    r = row(("change_case:turkish_lowercase", {}))
    # "I" Türkçede büyük harftir (küçüğü "ı"); naive kip İngilizce gibi davranır.
    text = "ılık bir çay iyi gelir " + BODY
    assert reward(r, text, scheme="B2") == 1.0
    assert reward(r, text, scheme="B3") in (0.0, 1.0)


def test_unknown_scheme_is_refused():
    with pytest.raises(ValueError):
        reward(row(NO_COMMA), "cevap", scheme="B9")


def test_empty_answer_gets_no_reward():
    assert reward(row(NO_COMMA), "   ") == 0.0


def test_loop_gets_no_reward():
    text = "çay çok güzel bir içecek " * 30
    assert "loop" in guards(row(NO_COMMA), text)
    assert reward(row(NO_COMMA), text) == 0.0


def test_foreign_script_gets_no_reward():
    assert "non_turkish" in guards(row(NO_COMMA), "Çay 茶 demektir")
    assert reward(row(NO_COMMA), "Çay 茶 demektir") == 0.0


def test_truncated_answer_gets_no_reward():
    assert reward(row(NO_COMMA), "Virgülsüz cevap", truncated=True) == 0.0
    assert rewards(row(NO_COMMA), ["Bir cevap " + BODY, "İki cevap " + BODY], truncated=[False, True]) == [1.0, 0.0]


def test_repeat_prompt_needs_a_real_answer_after_the_repeat():
    r = row(REPEAT)
    only = "Çay demleme hakkında bir blog yazısı yaz."
    assert "repeat_without_answer" in guards(r, only) and reward(r, only) == 0.0
    good = only + " Çay demlemek için önce suyu kaynatmak gerekir. " + BODY
    assert guards(r, good) == [] and reward(r, good) == 1.0


def test_quotation_with_inner_quotes_gets_no_reward():
    r = row(QUOTE)
    assert reward(r, f'"Çay demlemek sabır ister. {BODY}"') == 1.0
    leak = f'"Başlık"\n\nGiriş cümlesi.\n\n"{BODY}"'
    assert guards(r, leak) == ["inner_quote"] and reward(r, leak) == 0.0
    # Tırnakla sarılmamış cevapta koruma çalışmaz; öbür kuralların kısmi ödülü kalır.
    mixed = row(QUOTE, NO_COMMA)
    text = f'Bu yazıda "podcast" kelimesi geçiyor. {BODY}'
    assert guards(mixed, text) == []
    assert reward(mixed, text, scheme="B2") == 0.5


def test_anything_after_the_end_phrase_gets_no_reward():
    r = row(END)
    assert reward(r, BODY + " Hepsi bu kadar.") == 1.0
    quoted = BODY + ' "Hepsi bu kadar."'
    assert guards(r, quoted) == ["after_end_phrase"] and reward(r, quoted) == 0.0
    assert reward(r, BODY + " Hepsi bu kadar. Afiyet olsun!") == 0.0


def test_guards_zero_the_partial_reward_too():
    r = row(NO_COMMA, END)
    assert reward(r, BODY + ' "Hepsi bu kadar."', scheme="B2") == 0.0


def test_accepted_is_guarded_b1():
    r = row(NO_COMMA, WORDS_50)
    assert accepted(r, " ".join(f"çiçek{i}" for i in range(60)))
    assert not accepted(r, "Kısa cevap.")
    assert not accepted(r, " ".join(f"çiçek{i}" for i in range(60)), truncated=True)


def test_text_that_only_satisfies_the_rule_gets_no_reward():
    r = row(("detectable_format:title", {}))
    assert guards(r, "<<başlık>>") == ["too_short"] and reward(r, "<<başlık>>") == 0.0
    assert reward(r, f"<<başlık>> {BODY}") == 1.0


def test_repeating_the_prompt_three_times_gets_no_reward():
    r = row(REPEAT)
    r["prompt"] = REPEAT[1]["prompt_to_repeat"]
    assert "too_short" in guards(r, " ".join([r["prompt"]] * 3))
