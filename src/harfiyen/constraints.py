"""Kural (kısıt) kontrolleri.

Her kural, bir cevabın verilen kurala uyup uymadığını kodla söyler. Kural kimlikleri ve
argümanları bezir/IFEval_tr'deki (IFEval'in Türkçe uyarlaması) 24 kural türüyle aynıdır;
mantık IFEval'in (Zhou ve ark., 2023) kontrol koduna dayanır, Türkçe'ye duyarlı olan yerler
``TextOps`` üzerinden (``tr`` / ``naive`` modu) ayrışır.

Bilinen sınırlar:
* Anahtar kelime kuralları yüzey biçimine bakar; ekli biçimleri ("işler" -> "iş") tanımaz.
* ``change_case:turkish_*`` yalnızca büyük/küçük harfe bakar; dil kontrolü ayrı bir koruma
  olarak eklenecek (IFEval'in langdetect adımı karşılığı).
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import ClassVar

from .trtext import TextOps, get_ops

REGISTRY: dict[str, "Constraint"] = {}


def compare(relation: str, actual: int, threshold: int) -> bool:
    if relation == "less than":
        return actual < threshold
    if relation == "at least":
        return actual >= threshold
    raise ValueError(f"bilinmeyen karşılaştırma: {relation!r}")


def clean_kwargs(kw: Mapping[str, object] | None) -> dict[str, object]:
    """Veri setindeki None dolu argüman sözlüklerinden None'ları atar."""
    return {k: v for k, v in (kw or {}).items() if v is not None}


class Constraint:
    """Bir kural türü. ``id`` IFEval kimliği, ``args`` beklenen argüman adları."""

    id: ClassVar[str]
    args: ClassVar[tuple[str, ...]] = ()

    def check(self, response: str, kw: Mapping[str, object], ops: TextOps) -> bool:
        raise NotImplementedError


def register(cls: type[Constraint]) -> type[Constraint]:
    REGISTRY[cls.id] = cls()
    return cls


# --- Noktalama ve büyük/küçük harf -------------------------------------------


@register
class NoComma(Constraint):
    id = "punctuation:no_comma"

    def check(self, response, kw, ops):
        return "," not in response


@register
class TurkishCapital(Constraint):
    id = "change_case:turkish_capital"

    def check(self, response, kw, ops):
        # str.isupper() İ ve I'yı da büyük sayar; "ISTANBUL" yazımı kabul edilir.
        return response.isupper()


@register
class TurkishLowercase(Constraint):
    id = "change_case:turkish_lowercase"

    def check(self, response, kw, ops):
        return response.islower()


@register
class CapitalWordFrequency(Constraint):
    id = "change_case:capital_word_frequency"
    args = ("capital_frequency", "capital_relation")

    def check(self, response, kw, ops):
        n = sum(1 for w in ops.words(response) if w.isupper())
        return compare(kw["capital_relation"], n, kw["capital_frequency"])


# --- Uzunluk ------------------------------------------------------------------


@register
class NumberWords(Constraint):
    id = "length_constraints:number_words"
    args = ("relation", "num_words")

    def check(self, response, kw, ops):
        return compare(kw["relation"], len(ops.words(response)), kw["num_words"])


@register
class NumberSentences(Constraint):
    id = "length_constraints:number_sentences"
    args = ("relation", "num_sentences")

    def check(self, response, kw, ops):
        return compare(kw["relation"], len(ops.sentences(response)), kw["num_sentences"])


@register
class NumberParagraphs(Constraint):
    """Paragraflar *** ile ayrılır; baştaki/sondaki boş parça sayılmaz, aradaki boş parça hatadır."""

    id = "length_constraints:number_paragraphs"
    args = ("num_paragraphs",)

    def check(self, response, kw, ops):
        paragraphs = re.split(r"\s?\*\*\*\s?", response)
        n = len(paragraphs)
        for i, p in enumerate(paragraphs):
            if not p.strip():
                if i == 0 or i == len(paragraphs) - 1:
                    n -= 1
                else:
                    return False
        return n == kw["num_paragraphs"]


@register
class NthParagraphFirstWord(Constraint):
    """Paragraflar boş satırla (\\n\\n) ayrılır; n. paragrafın ilk kelimesi verilen kelime olmalı."""

    id = "length_constraints:nth_paragraph_first_word"
    args = ("num_paragraphs", "nth_paragraph", "first_word")
    _PUNCT = frozenset(".,?!'\"’“”‘:;")

    def check(self, response, kw, ops):
        paragraphs = re.split(r"\n\n", response)
        n = len(paragraphs)
        for p in paragraphs:
            if not p.strip():
                n -= 1
        nth = kw["nth_paragraph"]
        if nth > n:
            return False
        paragraph = paragraphs[nth - 1].strip()
        if not paragraph:
            return False
        word = paragraph.split()[0].strip().lstrip("'\"“‘")
        first = ""
        for ch in word:
            if ch in self._PUNCT:
                break
            first += ch
        return n == kw["num_paragraphs"] and ops.lower(first) == ops.lower(kw["first_word"])


# --- Anahtar kelimeler --------------------------------------------------------


@register
class KeywordExistence(Constraint):
    id = "keywords:existence"
    args = ("keywords",)

    def check(self, response, kw, ops):
        text = ops.lower(response)
        return all(ops.lower(k) in text for k in kw["keywords"])


@register
class KeywordFrequency(Constraint):
    id = "keywords:frequency"
    args = ("keyword", "frequency", "relation")

    def check(self, response, kw, ops):
        count = ops.lower(response).count(ops.lower(kw["keyword"]))
        return compare(kw["relation"], count, kw["frequency"])


@register
class ForbiddenWords(Constraint):
    id = "keywords:forbidden_words"
    args = ("forbidden_words",)

    def check(self, response, kw, ops):
        text = ops.lower(response)
        for word in kw["forbidden_words"]:
            if re.search(r"\b" + re.escape(ops.lower(word)) + r"\b", text):
                return False
        return True


@register
class LetterFrequency(Constraint):
    id = "keywords:letter_frequency"
    args = ("letter", "let_frequency", "let_relation")

    def check(self, response, kw, ops):
        count = ops.lower(response).count(ops.lower(kw["letter"]))
        return compare(kw["let_relation"], count, kw["let_frequency"])


# --- Biçim ---------------------------------------------------------------------


@register
class Placeholders(Constraint):
    id = "detectable_content:number_placeholders"
    args = ("num_placeholders",)

    def check(self, response, kw, ops):
        return len(re.findall(r"\[.*?\]", response)) >= kw["num_placeholders"]


@register
class Postscript(Constraint):
    id = "detectable_content:postscript"
    args = ("postscript_marker",)

    def check(self, response, kw, ops):
        text = ops.lower(response)
        marker = kw["postscript_marker"]
        if marker == "P.P.S":
            pattern = r"\s*p\.\s?p\.\s?s.*$"
        elif marker == "P.S.":
            pattern = r"\s*p\.\s?s\..*$"
        else:
            pattern = r"\s*" + re.escape(ops.lower(marker)) + r".*$"
        return bool(re.findall(pattern, text, flags=re.MULTILINE))


@register
class BulletList(Constraint):
    id = "detectable_format:number_bullet_lists"
    args = ("num_bullets",)

    def check(self, response, kw, ops):
        star = re.findall(r"^\s*\*[^\*].*$", response, flags=re.MULTILINE)
        dash = re.findall(r"^\s*-.*$", response, flags=re.MULTILINE)
        return len(star) + len(dash) == kw["num_bullets"]


@register
class ConstrainedResponse(Constraint):
    id = "detectable_format:constrained_response"
    OPTIONS = ("Cevabım evet.", "Cevabım hayır.", "Cevabım belki.")

    def check(self, response, kw, ops):
        value = response.strip()
        return any(option in value for option in self.OPTIONS)


@register
class HighlightedSections(Constraint):
    id = "detectable_format:number_highlighted_sections"
    args = ("num_highlights",)

    def check(self, response, kw, ops):
        n = 0
        for h in re.findall(r"\*[^\n\*]*\*", response):
            if h.strip("*").strip():
                n += 1
        for h in re.findall(r"\*\*[^\n\*]*\*\*", response):
            if h.removeprefix("**").removesuffix("**").strip():
                n += 1
        return n >= kw["num_highlights"]


@register
class MultipleSections(Constraint):
    id = "detectable_format:multiple_sections"
    args = ("section_spliter", "num_sections")

    def check(self, response, kw, ops):
        pattern = r"\s?" + re.escape(kw["section_spliter"]) + r"\s?\d+\s?"
        sections = re.split(pattern, response)
        return len(sections) - 1 >= kw["num_sections"]


@register
class JsonFormat(Constraint):
    id = "detectable_format:json_format"

    def check(self, response, kw, ops):
        value = response.strip()
        for prefix in ("```json", "```Json", "```JSON", "```"):
            value = value.removeprefix(prefix)
        value = value.removesuffix("```").strip()
        try:
            json.loads(value)
        except ValueError:
            return False
        return True


@register
class Title(Constraint):
    id = "detectable_format:title"

    def check(self, response, kw, ops):
        for title in re.findall(r"<<[^\n]+>>", response):
            if title.lstrip("<").rstrip(">").strip():
                return True
        return False


# --- Birleşik ve başlangıç/bitiş ----------------------------------------------


@register
class TwoResponses(Constraint):
    id = "combination:two_responses"

    def check(self, response, kw, ops):
        valid = []
        parts = response.split("******")
        for i, part in enumerate(parts):
            if not part.strip():
                if i != 0 and i != len(parts) - 1:
                    return False
            else:
                valid.append(part)
        return len(valid) == 2 and valid[0].strip() != valid[1].strip()


@register
class RepeatPrompt(Constraint):
    id = "combination:repeat_prompt"
    args = ("prompt_to_repeat",)

    def check(self, response, kw, ops):
        return ops.lower(response.strip()).startswith(ops.lower(kw["prompt_to_repeat"].strip()))


@register
class EndChecker(Constraint):
    id = "startend:end_checker"
    args = ("end_phrase",)

    def check(self, response, kw, ops):
        value = ops.lower(response.strip().strip(ops.quote_strip))
        return value.endswith(ops.lower(kw["end_phrase"].strip()))


@register
class Quotation(Constraint):
    id = "startend:quotation"

    def check(self, response, kw, ops):
        value = response.strip()
        return len(value) > 1 and value[0] in ops.quote_open and value[-1] in ops.quote_close


# --- Dış arayüz -----------------------------------------------------------------


def check(
    instruction_id: str,
    response: str,
    kwargs: Mapping[str, object] | None = None,
    *,
    mode: str = "tr",
) -> bool:
    """``response`` verilen kurala uyuyor mu? ``mode``: ``tr`` (Türkçeye duyarlı) ya da ``naive``."""
    try:
        constraint = REGISTRY[instruction_id]
    except KeyError:
        raise KeyError(f"bilinmeyen kural: {instruction_id!r}") from None
    return constraint.check(response, clean_kwargs(kwargs), get_ops(mode))
