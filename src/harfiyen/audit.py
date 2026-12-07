"""Elle denetim: kontrol kodu insanla aynı kararı veriyor mu?

Yöntem (docs/basari-olcutleri.md): birincil isteklerden sabit tohumla 100 istek seçilir; her
kural için bir insan, kontrol kodunun kararını görmeden "uydu" ya da "uymadı" der. Uyum =
aynı karar verilen kural sayısı / toplam kural sayısı.

Kullanım:
    python -m harfiyen.audit sample --run results/<koşu>     -> <koşu>/audit_sheet.jsonl
    (audit_sheet.jsonl içindeki her "human" alanını true ya da false yap)
    python -m harfiyen.audit tally --run results/<koşu>      -> <koşu>/audit.json
"""

from __future__ import annotations

import argparse
import json
import random
from collections.abc import Sequence
from pathlib import Path

from .constraints import check
from .gates import DEFAULT_CRITERIA, load_criteria
from .ifeval_tr import load_responses, load_rows

SHEET = "audit_sheet.jsonl"


def sample(rows: Sequence[dict], responses: dict[str, str], *, n: int, seed: int, exclude: set[str]) -> list[dict]:
    """Denetim sayfası: seçilen her istek için cevap ve boş bırakılmış insan kararları."""
    pool = sorted((r for r in rows if r["key"] not in exclude), key=lambda r: r["key"])
    chosen = random.Random(seed).sample(pool, min(n, len(pool)))
    return [
        {
            "key": r["key"],
            "prompt": r["prompt"],
            "response": responses[r["key"]],
            "rules": [
                {"id": cid, "kwargs": kw, "human": None}
                for cid, kw in zip(r["instruction_id_list"], r["kwargs"])
            ],
        }
        for r in sorted(chosen, key=lambda r: r["key"])
    ]


def tally(sheet: Sequence[dict], *, mode: str = "tr") -> dict:
    """İnsan kararlarını kontrol koduyla karşılaştırır. Doldurulmamış karar varsa hata verir."""
    n = agree = 0
    disagreements = []
    for item in sheet:
        for rule in item["rules"]:
            human = rule["human"]
            if not isinstance(human, bool):
                raise ValueError(f"istek {item['key']}, kural {rule['id']}: 'human' true ya da false olmalı")
            code = check(rule["id"], item["response"], rule["kwargs"], mode=mode)
            n += 1
            if code == human:
                agree += 1
            else:
                disagreements.append({"key": item["key"], "id": rule["id"], "human": human, "code": code})
    return {"n": n, "agree": agree, "n_prompts": len(sheet), "disagreements": disagreements}


def _read_sheet(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Elle denetim sayfası ve uyum hesabı")
    p.add_argument("cmd", choices=["sample", "tally"])
    p.add_argument("--run", required=True, help="koşu klasörü (içinde ifeval_tr.responses.jsonl)")
    p.add_argument("--data", default="data/ifeval_tr.jsonl")
    p.add_argument("--test", default="ifeval_tr")
    p.add_argument("--n", type=int, default=100)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--mode", choices=["tr", "naive"], default="tr")
    p.add_argument("--criteria", default=str(DEFAULT_CRITERIA))
    args = p.parse_args(argv)

    run = Path(args.run)
    sheet_path = run / SHEET
    if args.cmd == "sample":
        if sheet_path.exists():
            print(f"DURDURULDU: {sheet_path} zaten var; doldurulmuş kararların üzerine yazmıyorum")
            return 2
        exclude = set(load_criteria(args.criteria).get("exclude_keys", {}).get(args.test, []))
        responses = load_responses(run / f"{args.test}.responses.jsonl")
        sheet = sample(load_rows(args.data), responses, n=args.n, seed=args.seed, exclude=exclude)
        with open(sheet_path, "w", encoding="utf-8") as f:
            for item in sheet:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
        print(f"{len(sheet)} istek, {sum(len(i['rules']) for i in sheet)} kural: {sheet_path}")
        return 0

    try:
        result = tally(_read_sheet(sheet_path), mode=args.mode)
    except ValueError as e:
        print(f"DURDURULDU: {e}")
        return 2
    result["seed"] = args.seed
    (run / "audit.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"uyum {result['agree']}/{result['n']} = {result['agree'] / result['n']:.3f} ({result['n_prompts']} istek)")
    for d in result["disagreements"]:
        print(f"  ayrışma: istek {d['key']} | {d['id']} | insan {d['human']}, kod {d['code']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
