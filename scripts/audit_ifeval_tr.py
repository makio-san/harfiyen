#!/usr/bin/env python3
"""IFEval-TR'de kural argümanlarının istek metniyle tutarlı olup olmadığını denetler.

Metin argümanları (anahtar kelimeler, bitiş cümlesi, ilk kelime, ...) isteğin içinde geçmeli.
Geçmeyenler veri hatası adayıdır ve elle bakılmalıdır. Sayısal argümanlara bakmaz: IFEval,
"N'den fazla" ifadesini "en az N+1" olarak kodlar, bu yüzden rakamlar istekle birebir eşleşmez.

Kullanım: python scripts/audit_ifeval_tr.py   (önce scripts/fetch_ifeval_tr.py çalışmış olmalı)
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from harfiyen.ifeval_tr import load_rows  # noqa: E402
from harfiyen.trtext import tr_lower  # noqa: E402

# kural -> isteğin metninde geçmesi gereken argümanlar
TEXT_ARGS = {
    "combination:repeat_prompt": ["prompt_to_repeat"],
    "startend:end_checker": ["end_phrase"],
    "keywords:existence": ["keywords"],
    "keywords:forbidden_words": ["forbidden_words"],
    "keywords:frequency": ["keyword"],
    "length_constraints:nth_paragraph_first_word": ["first_word"],
    "detectable_content:postscript": ["postscript_marker"],
    "detectable_format:multiple_sections": ["section_spliter"],
}


def norm(s: str) -> str:
    return " ".join(tr_lower(s).split())


def main() -> None:
    rows = load_rows(ROOT / "data" / "ifeval_tr.jsonl")
    total: dict[str, int] = {}
    problems: list[tuple[str, str, str]] = []
    for row in rows:
        prompt = norm(row["prompt"])
        for cid, kw in zip(row["instruction_id_list"], row["kwargs"]):
            for arg in TEXT_ARGS.get(cid, []):
                values = kw[arg] if isinstance(kw[arg], list) else [kw[arg]]
                for value in values:
                    total[cid] = total.get(cid, 0) + 1
                    if norm(str(value)) not in prompt:
                        problems.append((row["key"], cid, str(value)))

    n_args = sum(total.values())
    print(f"{n_args} metin argümanı denetlendi, {len(problems)} tanesi istek metninde geçmiyor:")
    for key, cid, value in problems:
        print(f"  istek {key} | {cid} | argüman: {value[:100]!r}")
    print(f"etkilenen istek: {sorted({p[0] for p in problems})}")


if __name__ == "__main__":
    main()
