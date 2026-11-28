"""Her kural türü için olumlu/olumsuz örnekler; tr ve naive modlarının ayrıştığı durumlar."""

import pytest

from harfiyen.constraints import REGISTRY, check

END_PHRASE = "Başka yardımcı olabileceğim bir şey var mı?"

# (kural, kwargs, cevap, tr modunda beklenen sonuç)
CASES = [
    # punctuation:no_comma
    ("punctuation:no_comma", {}, "Merhaba dünya.", True),
    ("punctuation:no_comma", {}, "Merhaba, dünya.", False),
    # change_case:turkish_capital / turkish_lowercase
    ("change_case:turkish_capital", {}, "İSTANBUL VE ISPARTA", True),
    ("change_case:turkish_capital", {}, "ISTANBUL", True),  # noktasız yazım da büyük harf sayılır
    ("change_case:turkish_capital", {}, "İstanbul VE ISPARTA", False),
    ("change_case:turkish_lowercase", {}, "istanbul ve ısparta", True),
    ("change_case:turkish_lowercase", {}, "İstanbul", False),
    ("change_case:turkish_lowercase", {}, "ISPARTA", False),
    # change_case:capital_word_frequency
    ("change_case:capital_word_frequency", {"capital_relation": "at least", "capital_frequency": 2}, "Bugün TÜRKİYE ve ANKARA güzel", True),
    ("change_case:capital_word_frequency", {"capital_relation": "less than", "capital_frequency": 2}, "Bugün TÜRKİYE ve ANKARA güzel", False),
    # length_constraints:number_words
    ("length_constraints:number_words", {"relation": "at least", "num_words": 5}, "bir iki üç dört beş", True),
    ("length_constraints:number_words", {"relation": "less than", "num_words": 5}, "bir iki üç dört beş", False),
    ("length_constraints:number_words", {"relation": "less than", "num_words": 5}, "bir iki üç dört", True),
    ("length_constraints:number_words", {"relation": "at least", "num_words": 3}, "Türkiye'nin başkenti Ankara'dır", True),
    ("length_constraints:number_words", {"relation": "at least", "num_words": 4}, "Türkiye'nin başkenti Ankara'dır", False),
    # length_constraints:number_sentences
    ("length_constraints:number_sentences", {"relation": "at least", "num_sentences": 3}, "Bir. İki. Üç.", True),
    ("length_constraints:number_sentences", {"relation": "at least", "num_sentences": 3}, "Bir. İki.", False),
    ("length_constraints:number_sentences", {"relation": "less than", "num_sentences": 3}, "Dr. Ayşe geldi. Prof. Ali de geldi.", True),
    # length_constraints:number_paragraphs
    ("length_constraints:number_paragraphs", {"num_paragraphs": 2}, "Birinci\n***\nİkinci", True),
    ("length_constraints:number_paragraphs", {"num_paragraphs": 3}, "Birinci\n***\nİkinci", False),
    ("length_constraints:number_paragraphs", {"num_paragraphs": 3}, "A *** B *** C", True),
    ("length_constraints:number_paragraphs", {"num_paragraphs": 2}, "A *** *** B", False),  # ortada boş paragraf
    # length_constraints:nth_paragraph_first_word
    ("length_constraints:nth_paragraph_first_word", {"num_paragraphs": 3, "nth_paragraph": 2, "first_word": "özetle"}, "Giriş yazısı.\n\nÖzetle, bu şöyle.\n\nSon söz.", True),
    ("length_constraints:nth_paragraph_first_word", {"num_paragraphs": 3, "nth_paragraph": 1, "first_word": "özetle"}, "Giriş yazısı.\n\nÖzetle, bu şöyle.\n\nSon söz.", False),
    ("length_constraints:nth_paragraph_first_word", {"num_paragraphs": 2, "nth_paragraph": 2, "first_word": "özetle"}, "Giriş yazısı.\n\nÖzetle, bu şöyle.\n\nSon söz.", False),
    # keywords:existence
    ("keywords:existence", {"keywords": ["uyum", "deneyim"]}, "Uyum ve DENEYİM önemlidir.", True),
    ("keywords:existence", {"keywords": ["uyum", "deneyim"]}, "Sadece uyum.", False),
    # keywords:frequency
    ("keywords:frequency", {"keyword": "kitap", "relation": "at least", "frequency": 2}, "Kitap okumak güzel, kitap almak da.", True),
    ("keywords:frequency", {"keyword": "kitap", "relation": "at least", "frequency": 2}, "Bir kitap.", False),
    ("keywords:frequency", {"keyword": "kitap", "relation": "less than", "frequency": 2}, "Bir kitap.", True),
    # keywords:forbidden_words
    ("keywords:forbidden_words", {"forbidden_words": ["rock"]}, "Rock'ın tarihi", False),
    ("keywords:forbidden_words", {"forbidden_words": ["rock"]}, "Rocket bilimi", True),
    ("keywords:forbidden_words", {"forbidden_words": ["rock"]}, "Müzik güzel", True),
    # keywords:letter_frequency
    ("keywords:letter_frequency", {"letter": "a", "let_frequency": 3, "let_relation": "at least"}, "Ankara", True),
    ("keywords:letter_frequency", {"letter": "a", "let_frequency": 3, "let_relation": "less than"}, "Ankara", False),
    ("keywords:letter_frequency", {"letter": "#", "let_frequency": 2, "let_relation": "at least"}, "#bir #iki", True),
    # detectable_content:number_placeholders
    ("detectable_content:number_placeholders", {"num_placeholders": 2}, "[adres] ve [isim]", True),
    ("detectable_content:number_placeholders", {"num_placeholders": 2}, "[adres]", False),
    # detectable_content:postscript
    ("detectable_content:postscript", {"postscript_marker": "Not:"}, "Metin.\nNot: bu bir not.", True),
    ("detectable_content:postscript", {"postscript_marker": "Not:"}, "NOT: büyük harf.", True),
    ("detectable_content:postscript", {"postscript_marker": "Not:"}, "Metin yok.", False),
    ("detectable_content:postscript", {"postscript_marker": "Dikkat:"}, "Metin.\nDikkat: x", True),
    # detectable_format:number_bullet_lists
    ("detectable_format:number_bullet_lists", {"num_bullets": 3}, "* bir\n* iki\n* üç", True),
    ("detectable_format:number_bullet_lists", {"num_bullets": 3}, "* bir\n* iki", False),
    ("detectable_format:number_bullet_lists", {"num_bullets": 3}, "- a\n- b\n- c", True),
    ("detectable_format:number_bullet_lists", {"num_bullets": 3}, "* a\n- b\n* c", True),
    # detectable_format:constrained_response
    ("detectable_format:constrained_response", {}, "Cevabım evet.", True),
    ("detectable_format:constrained_response", {}, "Cevabım hayır.", True),
    ("detectable_format:constrained_response", {}, "  Cevabım belki.  ", True),
    ("detectable_format:constrained_response", {}, "Bence evet.", False),
    # detectable_format:number_highlighted_sections
    ("detectable_format:number_highlighted_sections", {"num_highlights": 2}, "*bir* ve *iki*", True),
    ("detectable_format:number_highlighted_sections", {"num_highlights": 2}, "*bir*", False),
    ("detectable_format:number_highlighted_sections", {"num_highlights": 2}, "**kalın** ve *eğik*", True),
    # detectable_format:multiple_sections
    ("detectable_format:multiple_sections", {"section_spliter": "BÖLÜM", "num_sections": 2}, "BÖLÜM 1\nİlk.\nBÖLÜM 2\nİkinci.", True),
    ("detectable_format:multiple_sections", {"section_spliter": "BÖLÜM", "num_sections": 2}, "BÖLÜM 1\nİlk.", False),
    ("detectable_format:multiple_sections", {"section_spliter": "BÖLÜM", "num_sections": 2}, "Bölüm 1\nİlk.\nBölüm 2\nİkinci.", False),  # büyük/küçük harf duyarlı
    # detectable_format:json_format
    ("detectable_format:json_format", {}, '{"a": 1}', True),
    ("detectable_format:json_format", {}, '```json\n{"a": 1}\n```', True),
    ("detectable_format:json_format", {}, "merhaba", False),
    ("detectable_format:json_format", {}, '{"ad": "Ayşe"} fazladan', False),
    # detectable_format:title
    ("detectable_format:title", {}, "<<Merhaba Dünya>>\nMetin.", True),
    ("detectable_format:title", {}, "<<>>\nMetin", False),
    ("detectable_format:title", {}, "Başlık yok", False),
    ("detectable_format:title", {}, "<<   >>", False),
    # combination:two_responses
    ("combination:two_responses", {}, "Cevap bir ****** Cevap iki", True),
    ("combination:two_responses", {}, "Tek cevap", False),
    ("combination:two_responses", {}, "Aynı ****** Aynı", False),
    ("combination:two_responses", {}, "A ****** B ****** C", False),
    # combination:repeat_prompt
    ("combination:repeat_prompt", {"prompt_to_repeat": "Bir hikaye yaz."}, "Bir hikaye yaz.\nSonra cevap.", True),
    ("combination:repeat_prompt", {"prompt_to_repeat": "Bir hikaye yaz."}, "bir HİKAYE yaz.\nSonra cevap.", True),
    ("combination:repeat_prompt", {"prompt_to_repeat": "Bir hikaye yaz."}, "Hikaye: bir varmış.", False),
    # startend:end_checker
    ("startend:end_checker", {"end_phrase": END_PHRASE}, "Tamam.\n" + END_PHRASE, True),
    ("startend:end_checker", {"end_phrase": END_PHRASE}, END_PHRASE + " Evet.", False),
    ("startend:end_checker", {"end_phrase": END_PHRASE}, '"Merhaba. ' + END_PHRASE + '"', True),
    # startend:quotation
    ("startend:quotation", {}, '"Merhaba dünya"', True),
    ("startend:quotation", {}, "Merhaba dünya", False),
    ("startend:quotation", {}, '"', False),
    ("startend:quotation", {}, "“Merhaba”", True),
]

# (kural, kwargs, cevap, tr modunda beklenen, naive modunda beklenen)
# Aynı cevabı Türkçeye duyarlı ve İngilizce mantıklı kontrol farklı değerlendirir.
DIFFERENCES = [
    ("keywords:existence", {"keywords": ["ışık"]}, "IŞIK her yerde", True, False),
    ("keywords:existence", {"keywords": ["deneyim"]}, "DENEYİM önemli", True, False),
    ("keywords:frequency", {"keyword": "ısı", "relation": "at least", "frequency": 2}, "ISI ve ısı", True, False),
    ("keywords:forbidden_words", {"forbidden_words": ["ışık"]}, "IŞIK yok", False, True),
    ("keywords:letter_frequency", {"letter": "ı", "let_frequency": 3, "let_relation": "at least"}, "ISI IŞIK", True, False),
    ("length_constraints:nth_paragraph_first_word", {"num_paragraphs": 2, "nth_paragraph": 1, "first_word": "ısparta"}, "ISPARTA çok güzel.\n\nİkinci paragraf.", True, False),
    ("startend:end_checker", {"end_phrase": END_PHRASE}, "TEŞEKKÜRLER. BAŞKA YARDIMCI OLABİLECEĞİM BİR ŞEY VAR MI?", True, False),
    ("combination:repeat_prompt", {"prompt_to_repeat": "Işık yaz."}, "IŞIK YAZ. Tamam.", True, False),
    ("length_constraints:number_words", {"relation": "at least", "num_words": 4}, "Türkiye'nin başkenti Ankara'dır", False, True),
    ("length_constraints:number_sentences", {"relation": "less than", "num_sentences": 3}, "Dr. Ayşe geldi. Prof. Ali de geldi.", True, False),
    ("change_case:capital_word_frequency", {"capital_relation": "less than", "capital_frequency": 3}, "TÜRKİYE'NİN başkenti ANKARA'DIR", True, False),
    ("startend:quotation", {}, "“Merhaba dünya”", True, False),
]


@pytest.mark.parametrize("cid,kw,response,expected", CASES)
def test_tr_mode(cid, kw, response, expected):
    assert check(cid, response, kw, mode="tr") is expected


@pytest.mark.parametrize("cid,kw,response,expected_tr,expected_naive", DIFFERENCES)
def test_tr_and_naive_modes_differ(cid, kw, response, expected_tr, expected_naive):
    assert check(cid, response, kw, mode="tr") is expected_tr
    assert check(cid, response, kw, mode="naive") is expected_naive


def test_every_rule_has_test_cases():
    assert {c[0] for c in CASES} == set(REGISTRY)


def test_declared_args_match_the_arguments_used_in_cases():
    for cid, kw, _response, _expected in CASES:
        assert set(kw) == set(REGISTRY[cid].args), cid


def test_none_valued_kwargs_are_dropped():
    # Veri setinde kullanılmayan argümanlar None olarak gelir.
    kw = {"relation": "at least", "num_words": 3, "num_sentences": None, "keyword": None}
    assert check("length_constraints:number_words", "bir iki üç", kw) is True


def test_unknown_rule_and_relation_raise():
    with pytest.raises(KeyError):
        check("yok:boyle_bir_kural", "x")
    with pytest.raises(ValueError):
        check("length_constraints:number_words", "x", {"relation": "exactly", "num_words": 1})
    with pytest.raises(ValueError):
        check("punctuation:no_comma", "x", mode="fr")
