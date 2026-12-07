#!/usr/bin/env python3
"""bezir/IFEval_tr verisini Hugging Face datasets-server üzerinden indirir.

Çıktı: data/ifeval_tr.jsonl (depoya girmez, .gitignore'da). Her satır: key, prompt,
instruction_id_list (liste) ve kwargs (kural başına sözlük, None değerler atılmış).
Yalnızca standart kütüphane kullanır. Veri kartına göre lisans: Apache-2.0.
"""

from __future__ import annotations

import ast
import json
import urllib.request
from pathlib import Path

DATASET = "bezir/IFEval_tr"
URL = (
    "https://datasets-server.huggingface.co/rows"
    "?dataset={ds}&config=default&split=train&offset={off}&length=100"
)
OUT = Path(__file__).resolve().parents[1] / "data" / "ifeval_tr.jsonl"


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "dataset-fetch/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def literal(value):
    return ast.literal_eval(value) if isinstance(value, str) else value


def main() -> None:
    rows: list[dict] = []
    offset = 0
    while True:
        page = fetch_json(URL.format(ds=DATASET, off=offset))
        batch = [item["row"] for item in page.get("rows", [])]
        if not batch:
            break
        rows += batch
        offset += len(batch)
        if offset >= page.get("num_rows_total", offset):
            break

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        for r in rows:
            ids = literal(r["instruction_id_list"])
            kws = [{k: v for k, v in (kw or {}).items() if v is not None} for kw in literal(r["kwargs"])]
            record = {"key": str(r["key"]), "prompt": r["prompt"], "instruction_id_list": ids, "kwargs": kws}
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(f"{len(rows)} satır yazıldı: {OUT}")


if __name__ == "__main__":
    main()
