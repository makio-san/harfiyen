#!/usr/bin/env python3
"""CETVEL alt kümesinin üç veri setini Hugging Face datasets-server üzerinden indirir.

Çıktı: data/cetvel/<görev>.jsonl (depoya girmez). Satırlar ortak biçimdedir
(harfiyen.cetvel.normalize). Yalnızca standart kütüphane kullanır. Sonunda her dosyanın
SHA-256 özetini basar; özetler config/gates.json içindeki değerlerle aynı olmalı.
"""

from __future__ import annotations

import hashlib
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from harfiyen.cetvel import normalize  # noqa: E402

SOURCES = {
    "exams_tr": ("mhardalov/exams", "crosslingual_tr", "validation"),
    "belebele_tr": ("facebook/belebele", "tur_Latn", "test"),
    "xcopa_tr": ("cambridgeltl/xcopa", "tr", "test"),
}
URL = "https://datasets-server.huggingface.co/rows?dataset={ds}&config={cfg}&split={split}&offset={off}&length=100"
OUT = ROOT / "data" / "cetvel"


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "dataset-fetch/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_rows(ds: str, cfg: str, split: str) -> list[dict]:
    rows: list[dict] = []
    while True:
        page = fetch_json(URL.format(ds=urllib.parse.quote(ds, safe=""), cfg=cfg, split=split, off=len(rows)))
        batch = [item["row"] for item in page.get("rows", [])]
        rows += batch
        if not batch or len(rows) >= page.get("num_rows_total", len(rows)):
            return rows


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for task, source in SOURCES.items():
        raw = fetch_rows(*source)
        items = [x for x in (normalize(task, r, i) for i, r in enumerate(raw)) if x is not None]
        path = OUT / f"{task}.jsonl"
        with open(path, "w", encoding="utf-8") as f:
            for item in items:
                f.write(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        print(f"{task}: {len(raw)} satır, {len(raw) - len(items)} bozuk atıldı, {len(items)} yazıldı | sha256 {digest}")


if __name__ == "__main__":
    main()
