from harfiyen.trtext import get_ops, naive_sentences, tr_lower, tr_sentences, tr_upper


def test_tr_lower_dotless_and_dotted_i():
    assert tr_lower("ISPARTA") == "ısparta"
    assert tr_lower("İSTANBUL") == "istanbul"
    assert tr_lower("Işık İlker") == "ışık ilker"


def test_python_lower_is_wrong_for_turkish():
    # tr_lower'ın neden var olduğunu belgeleyen test: str.lower() Türkçe harflerde yanlış sonuç verir.
    assert "ISPARTA".lower() == "isparta"
    assert len("İSTANBUL".lower()) == len("İSTANBUL") + 1  # 'i' + birleşik nokta


def test_tr_upper():
    assert tr_upper("ışık") == "IŞIK"
    assert tr_upper("istanbul") == "İSTANBUL"


def test_decomposed_capital_dotted_i_is_normalised():
    assert tr_lower("İSTANBUL") == "istanbul"


def test_tr_words_keep_apostrophe_hyphen_and_numbers_together():
    ops = get_ops("tr")
    assert ops.words("Türkiye'nin başkenti Ankara'dır.") == ["Türkiye'nin", "başkenti", "Ankara'dır"]
    assert ops.words("e-posta adresi") == ["e-posta", "adresi"]
    assert ops.words("2023'te") == ["2023'te"]
    assert ops.words("Fiyat 1.250,50 TL oldu.") == ["Fiyat", "1.250,50", "TL", "oldu"]
    assert ops.words("3. sınıf") == ["3", "sınıf"]
    assert ops.words("**vurgu** — ve * işaretler") == ["vurgu", "ve", "işaretler"]


def test_naive_words_split_at_apostrophe():
    assert len(get_ops("naive").words("Türkiye'nin başkenti Ankara'dır.")) == 5


def test_tr_sentences_handle_abbreviations():
    assert len(tr_sentences("Dr. Ayşe geldi. Prof. Ali de geldi.")) == 2
    assert len(naive_sentences("Dr. Ayşe geldi. Prof. Ali de geldi.")) == 4


def test_tr_sentences_ordinals_and_list_numbers():
    assert len(tr_sentences("Okula 3. sınıfta başladım. Mutluyum.")) == 2
    assert len(tr_sentences("Cevap 5. Sonra devam.")) == 2
    assert len(tr_sentences("1. Elma\n2. Armut\n3. Muz")) == 1
    assert len(naive_sentences("1. Elma\n2. Armut\n3. Muz")) == 4


def test_tr_sentences_terminators_and_ellipsis():
    assert len(tr_sentences("Merhaba! Nasılsın? İyiyim.")) == 3
    assert len(tr_sentences("Bilmiyorum... Belki.")) == 2
    assert len(tr_sentences("Bilmiyorum... belki.")) == 1


def test_tr_sentences_endable_abbreviation():
    assert len(tr_sentences("Elma, armut vb. Bunlar meyve.")) == 2
    assert len(tr_sentences("Elma, armut vb. gibi meyveler.")) == 1


def test_tr_sentences_initials():
    assert len(tr_sentences("M. Kemal Ankara'ya geldi.")) == 1


def test_blank_line_separates_blocks():
    assert len(tr_sentences("Başlık\n\nİlk cümle. İkinci cümle.")) == 3
