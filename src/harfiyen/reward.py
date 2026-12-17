"""Eğitim ödülü: kontrol kodunun kararı + korumalar.

Test puanlaması (``ifeval_tr``) özgün IFEval mantığında kalır. Ödül ise kontrol kodunun bilinen açıklarını
kapatır (docs/basari-olcutleri.md, "Eğitim ödülü korumaları"): korumalardan biri tetiklenirse ödül 0 olur.

Koşullar:
- B1: kuralların hepsine uyulduysa 1, yoksa 0.
- B2: uyulan kuralların oranı (0 ile 1 arası).
- B3: B2, ama kontrol kodu ``naive`` (İngilizce mantıklı) kipte çalışır.
A1, korumalı B1 ödülü 1 olan cevaplarla eğitilir (``accepted``).

``too_short`` ve ``off_topic`` korumaları ilk pilottan sonra eklendi: model görevi bırakıp yalnızca kuralı
sağlayan en kısa metni yazmayı öğrenmişti (docs/ilerleme.md, 2026-12-13).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from .answer import problems
from .constraints import check
from .diagnostics import foreign_scripts, is_loop, is_non_turkish
from .trtext import get_ops

QUOTES = "\"“”„«»"
REPEAT_MIN_WORDS = 5  # "isteği tekrar et" kuralında tekrardan sonra en az bu kadar kelime olmalı
SCHEMES = {"B1": ("all", "tr"), "B2": ("fraction", "tr"), "B3": ("fraction", "naive")}


def guards(row: Mapping, response: str, *, truncated: bool = False) -> list[str]:
    """Tetiklenen korumaların adları. Boş liste: ödül kontrol kodunun kararına göre verilir."""
    ops = get_ops("tr")
    hit = []
    if is_loop(response):
        hit.append("loop")
    if foreign_scripts(response) or is_non_turkish(response):
        hit.append("non_turkish")
    if truncated:
        hit.append("truncated")
    hit.extend(problems(row, response))
    text = response.strip()
    for rule_id, kw in zip(row["instruction_id_list"], row["kwargs"]):
        if rule_id == "combination:repeat_prompt":
            repeated = kw["prompt_to_repeat"].strip()
            rest = text[len(repeated) :] if ops.lower(text).startswith(ops.lower(repeated)) else text
            if len(ops.words(rest)) < REPEAT_MIN_WORDS:
                hit.append("repeat_without_answer")
        elif rule_id == "startend:quotation":
            wrapped = len(text) > 1 and text[0] in QUOTES and text[-1] in QUOTES
            if wrapped and any(ch in QUOTES for ch in text[1:-1]):
                hit.append("inner_quote")
        elif rule_id == "startend:end_checker":
            if not text.endswith(kw["end_phrase"].strip()):
                hit.append("after_end_phrase")
    return hit


def rule_flags(row: Mapping, response: str, *, mode: str = "tr") -> list[bool]:
    return [check(rid, response, kw, mode=mode) for rid, kw in zip(row["instruction_id_list"], row["kwargs"])]


def reward(row: Mapping, response: str, *, scheme: str = "B2", truncated: bool = False) -> float:
    """Bir cevabın ödülü (0 ile 1 arası)."""
    try:
        kind, mode = SCHEMES[scheme]
    except KeyError:
        raise ValueError(f"bilinmeyen ödül türü: {scheme!r} (B1, B2 ya da B3)") from None
    if not response.strip() or guards(row, response, truncated=truncated):
        return 0.0
    flags = rule_flags(row, response, mode=mode)
    if kind == "all":
        return float(all(flags))
    return sum(flags) / len(flags)


def accepted(row: Mapping, response: str, *, truncated: bool = False) -> bool:
    """A1 için: cevap korumalı B1 ödülünden 1 alıyor mu?"""
    return reward(row, response, scheme="B1", truncated=truncated) == 1.0


def rewards(row: Mapping, responses: Sequence[str], *, scheme: str = "B2", truncated: Sequence[bool] | None = None) -> list[float]:
    """Aynı isteğe yazılmış bir grup cevabın ödülleri (GRPO grubu)."""
    cut = truncated if truncated is not None else [False] * len(responses)
    return [reward(row, r, scheme=scheme, truncated=t) for r, t in zip(responses, cut)]
