"""Gerçek cevap ölçüsü: cevap görevi yapmaya çalışıyor mu, yoksa yalnızca kuralı mı sağlıyor?

Kontrol kodu yalnızca kurala bakar. Pilotta model bunu kullandı: "kısa bir deneme yaz, başlık olsun"
isteğine ``<<başlık>>`` yazdı ve tam puan aldı (docs/ilerleme.md, 2026-12-13). Burada iki belirti aranır:

    too_short   istekten kopyalanmamış farklı kelime sayısı ``MIN_OWN_WORDS``'ten az
    off_topic   isteğin konusundan tek bir kelime bile geçmiyor (yalnızca konusu bilinen yapay isteklerde)

Ölçü yazının iyi olup olmadığını söylemez; konu kelimesi serpiştirilmiş anlamsız bir metin geçebilir.
Yapay isteklerdeki bütün uzunluk kuralları en az 20 kelimelik bir cevaba izin verir.
"""

from __future__ import annotations

from collections.abc import Mapping

from .topics import FORMS, SUBJECTS
from .trtext import get_ops, tr_lower

MIN_OWN_WORDS = 20
COPY_NGRAM = 4
STEM_MAX = 5
STOPWORDS = frozenset({"için", "ile", "gibi", "bir", "daha", "olarak", "yapmak", "etmek", "olmak"})


def _words(text: str) -> list[str]:
    return [tr_lower(w) for w in get_ops("tr").words(text)]


def own_words(prompt: str, response: str) -> set[str]:
    """Cevabın farklı kelimeleri; istekten aynen alınmış (en az 4 kelimelik) parçalar sayılmaz."""
    asked, words = _words(prompt), _words(response)
    grams = {tuple(asked[i : i + COPY_NGRAM]) for i in range(len(asked) - COPY_NGRAM + 1)}
    copied: set[int] = set()
    for i in range(len(words) - COPY_NGRAM + 1):
        if tuple(words[i : i + COPY_NGRAM]) in grams:
            copied.update(range(i, i + COPY_NGRAM))
    return {w for i, w in enumerate(words) if i not in copied}


def _stem(word: str) -> str:
    """Kaba kök: son harf atılır (kitap -> kitabı), en çok 5 harf kalır."""
    return word[:-1][:STEM_MAX] if len(word) > 4 else word


def _build_topics() -> dict[str, frozenset[str]]:
    out = {}
    for subject, keywords in SUBJECTS:
        words = {w for text in (subject, *keywords) for w in _words(text)}
        out[tr_lower(subject)] = frozenset(_stem(w) for w in words if len(w) > 2 and w not in STOPWORDS)
    return out


_TOPICS = _build_topics()
_TAILS = tuple(tr_lower(form.replace("{S}", "")) for form in FORMS)


def topic_stems(prompt: str) -> frozenset[str] | None:
    """Yapay isteğin konu kökleri. İstek bizim kalıplarımızdan değilse None (konu bilinmiyor)."""
    text = tr_lower(prompt)
    for subject, stems in _TOPICS.items():
        if text.startswith(subject) and text[len(subject) :].startswith(_TAILS):
            return stems
    return None


def problems(row: Mapping, response: str) -> list[str]:
    """Gerçek cevap olmama nedenleri. Boş liste: cevap görevi yapmaya çalışıyor."""
    own = own_words(row["prompt"], response)
    hit = []
    if len(own) < MIN_OWN_WORDS:
        hit.append("too_short")
    stems = topic_stems(row["prompt"])
    if stems and not any(w.startswith(s) for w in own for s in stems):
        hit.append("off_topic")
    return hit
