"""Türkçeye uygun metin araçları.

İki mod var:

* ``tr``    : Türkçe harf kurallarına (I/ı ve İ/i), kesme işaretli eklere (Türkiye'nin),
              Türkçe kısaltmalara ve sıra sayılarına (3. sınıf) duyarlı.
* ``naive`` : İngilizce mantıkla yazılmış kontrol (``str.lower()``, ``\\w+`` ile kelime
              sayımı, noktadan sonra boşlukta cümle bölme). Yalnızca "kontrol kodunun Türkçeye
              uygun olması fark yaratıyor mu?" ablasyonu için var; asıl eğitim ve ölçümde ``tr``.
"""

from __future__ import annotations

import re
import unicodedata

__all__ = [
    "nfc",
    "tr_lower",
    "tr_upper",
    "tr_sentences",
    "naive_sentences",
    "TextOps",
    "TurkishOps",
    "NaiveOps",
    "get_ops",
]


def nfc(s: str) -> str:
    """Unicode NFC: 'I' + birleşik nokta (U+0307) gibi dizileri tek karaktere ('İ') çevirir."""
    return unicodedata.normalize("NFC", s)


def tr_lower(s: str) -> str:
    """Türkçe küçük harf: I -> ı, İ -> i.

    Python'un ``str.lower()``'ı I -> i yapar ve İ'yi iki karaktere ('i' + birleşik nokta) böler.
    """
    return nfc(s).replace("İ", "i").replace("I", "ı").lower()


def tr_upper(s: str) -> str:
    """Türkçe büyük harf: i -> İ, ı -> I."""
    return nfc(s).replace("i", "İ").replace("ı", "I").upper()


# --- Kelimeler ---------------------------------------------------------------

# Önce ayraçlı sayılar (1.250,50  3,5  12.03.2026), sonra harf/rakam dizileri. Kesme işareti ve
# tire kelimeyi bölmez: Türkiye'nin, e-posta, 2023'te tek kelime sayılır.
_WORD_TR = re.compile(r"\d+(?:[.,]\d+)+(?:['’][^\W_]+)?|[^\W_]+(?:['’\-][^\W_]+)*")
_WORD_NAIVE = re.compile(r"\w+")


# --- Cümleler ----------------------------------------------------------------

_TERMINATOR = re.compile(r"""([.!?…]+)(['"”’)\]»]*)(\s+|$)""")

# Cümleyi bitirmeyen kısaltmalar (unvanlar, adres ve sıra kısaltmaları).
_NEVER_END = frozenset(
    {
        "dr", "prof", "doç", "yrd", "av", "sn", "hz", "alb", "müh", "uzm", "arş", "öğr", "gör",
        "dt", "ecz", "bşk", "örn", "bkz", "mah", "cad", "sok", "tel", "no", "yy",
    }
)
# Cümleyi bitirebilen kısaltmalar: ardından büyük harf ya da rakam geliyorsa yeni cümle say.
_MAY_END = frozenset({"vb", "vs", "vd"})


def _is_boundary(block: str, m: re.Match) -> bool:
    """``m`` (nokta/ünlem/soru işareti öbeği) gerçekten bir cümle sonu mu?"""
    term = m.group(1)
    after = block[m.end() : m.end() + 1]  # sonraki cümlenin ilk karakteri ('' = metin sonu)

    if term.strip("."):  # '!', '?' ya da '…' içeriyor
        return True
    if len(term) >= 2:  # '...' üç nokta: ardından büyük harf/rakam/tırnak geliyorsa cümle sonu
        return after == "" or after.isupper() or after.isdigit() or after in "\"'“‘("

    prev = re.search(r"([^\W_]+)$", block[: m.start(1)])
    if prev is None:
        return True
    word = prev.group(1)
    low = tr_lower(word)

    if word.isdigit() and len(word) <= 2:
        # Liste numarası ("1. Elma") ya da sıra sayısı ("3. sınıf"): cümle sonu değil.
        # "Cevap 5. Sonra ..." gibi büyük harfle devam eden satır ortası ise cümle sonu.
        line_start = block.rfind("\n", 0, m.start(1)) + 1
        before = block[line_start : m.start(1) - len(word)]
        at_line_start = before.strip(" \t-*•(") == ""
        return not (at_line_start or after.islower())
    if len(word) == 1 and word.isalpha() and word.isupper():
        return False  # baş harf: "M. Kemal", "T.C."
    if low in _NEVER_END:
        return False
    if low in _MAY_END:
        return after == "" or after.isupper() or after.isdigit()
    return True


def _split_block(block: str) -> list[str]:
    if not block:
        return []
    sentences: list[str] = []
    start = 0
    for m in _TERMINATOR.finditer(block):
        if not _is_boundary(block, m):
            continue
        sentences.append(block[start : m.end()].strip())
        start = m.end()
    tail = block[start:].strip()
    if tail:
        sentences.append(tail)
    return [s for s in sentences if s]


def tr_sentences(text: str) -> list[str]:
    """Türkçe cümle bölme: kısaltmaları, sıra sayılarını ve liste numaralarını cümle sonu saymaz.

    Boş satırla ayrılan bloklar ayrı cümle gruplarıdır.
    """
    out: list[str] = []
    for block in re.split(r"\n\s*\n", nfc(text).strip()):
        out.extend(_split_block(block.strip()))
    return out


def naive_sentences(text: str) -> list[str]:
    """İngilizce mantık: '.', '!' ya da '?' sonrası boşlukta böl."""
    return [p for p in re.split(r"(?<=[.!?])\s+", text.strip()) if p.strip()]


# --- Mod nesneleri -----------------------------------------------------------


class TextOps:
    """Kontrol kodunun kullandığı metin işlemleri. Alt sınıflar modu belirler."""

    name = "base"
    quote_open = '"'  # cevabı saran tırnağın açılış/kapanış karakterleri
    quote_close = '"'
    quote_strip = '"'  # cümle sonundaki tırnakları soyarken

    def lower(self, s: str) -> str:
        raise NotImplementedError

    def words(self, s: str) -> list[str]:
        raise NotImplementedError

    def sentences(self, s: str) -> list[str]:
        raise NotImplementedError


class TurkishOps(TextOps):
    name = "tr"
    quote_open = '"“'
    quote_close = '"”'
    quote_strip = '"“”'

    def lower(self, s: str) -> str:
        return tr_lower(s)

    def words(self, s: str) -> list[str]:
        return _WORD_TR.findall(nfc(s))

    def sentences(self, s: str) -> list[str]:
        return tr_sentences(s)


class NaiveOps(TextOps):
    name = "naive"

    def lower(self, s: str) -> str:
        return s.lower()

    def words(self, s: str) -> list[str]:
        return _WORD_NAIVE.findall(s)

    def sentences(self, s: str) -> list[str]:
        return naive_sentences(s)


_OPS = {"tr": TurkishOps(), "naive": NaiveOps()}


def get_ops(mode: str = "tr") -> TextOps:
    try:
        return _OPS[mode]
    except KeyError:
        raise ValueError(f"bilinmeyen mod: {mode!r} (tr ya da naive olmalı)") from None
