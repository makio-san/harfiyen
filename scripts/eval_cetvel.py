#!/usr/bin/env python3
"""Bir modeli CETVEL alt kümesinde ölçer (bilgi kaybı eşiği için).

Her soru için tek ileri geçiş: modelin ilk cevap token'ında seçenek harflerine verdiği puanlar
karşılaştırılır (harfiyen.cetvel). Çıktı: <koşu>/cetvel.json (özet) ve
<koşu>/cetvel.predictions.jsonl (soru başına tahmin). Yarıda kalırsa kaldığı yerden devam eder.

Örnek:
    .venv/bin/python scripts/fetch_cetvel.py
    PYTHONPATH=src .venv/bin/python scripts/eval_cetvel.py --model Qwen/Qwen3.5-2B --run results/a0-qwen3.5-2b
    (eğitilmiş model için: --adapter <LoRA klasörü>)
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from harfiyen.cetvel import LETTERS, PROMPT_VERSION, TASKS, build_prompt, load_items, pick, summarize  # noqa: E402
from harfiyen.gates import DEFAULT_CRITERIA, GateError, check_data, load_criteria  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description="CETVEL alt kümesi ölçümü")
    p.add_argument("--model", required=True)
    p.add_argument("--adapter", help="eğitilmiş LoRA ağırlıklarının klasörü")
    p.add_argument("--run", required=True)
    p.add_argument("--data", default=str(ROOT / "data" / "cetvel"))
    p.add_argument("--limit", type=int, default=None, help="görev başına ilk N soru (deneme için; cetvel.json yazılmaz)")
    p.add_argument(
        "--batch-size", type=int, default=1,
        help="1: dolgu yok, sonuç paketlemeden bağımsız. Daha büyük paketlerde dolgu, birbirine yakın "
        "puanlı sorularda tahmini değiştirebilir (bfloat16 ile 48 soruda 2); karşılaştırmalarda aynı değer kullanılmalı",
    )
    p.add_argument("--device", default="auto", choices=["auto", "mps", "cpu", "cuda"])
    p.add_argument("--dtype", default="auto", choices=["auto", "bfloat16", "float16", "float32"])
    p.add_argument("--criteria", default=str(DEFAULT_CRITERIA))
    args = p.parse_args()

    criteria = load_criteria(args.criteria)
    try:
        digests = {t: check_data(f"cetvel/{t}", Path(args.data) / f"{t}.jsonl", criteria) for t in TASKS}
    except GateError as e:
        print(f"DURDURULDU: {e}", file=sys.stderr)
        return 2
    items = load_items(args.data)
    if args.limit:
        items = [i for t in TASKS for i in [x for x in items if x["task"] == t][: args.limit]]

    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer

    from generate import code_commit, resolve_model

    device = args.device
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else "cpu")
    dtype = (torch.bfloat16 if device in ("cuda", "mps") else torch.float32) if args.dtype == "auto" else getattr(torch, args.dtype)

    run = Path(args.run)
    run.mkdir(parents=True, exist_ok=True)
    pred_path = run / ("cetvel.predictions.jsonl" if not args.limit else "cetvel.deneme.jsonl")
    done: dict[str, int] = {}
    stamp = run / "cetvel.batch_size"
    if pred_path.exists() and not args.limit:
        if not stamp.exists() or stamp.read_text().strip() != str(args.batch_size):
            raise SystemExit(f"DURDURULDU: {pred_path} başka bir paket boyutuyla başlamış; dosyayı kaldır ya da aynı değeri ver")
    if not args.limit:
        stamp.write_text(f"{args.batch_size}\n")
    if pred_path.exists():
        with open(pred_path, encoding="utf-8") as f:
            done = {d["id"]: d["pred"] for d in map(json.loads, filter(str.strip, f))}
    todo = sorted((i for i in items if i["id"] not in done), key=lambda i: len(build_prompt(i)))
    print(f"{len(items)} soru, {len(done)} hazır, {len(todo)} ölçülecek | cihaz {device}, {dtype}", file=sys.stderr)

    model_path, revision = resolve_model(args.model)
    tok = AutoTokenizer.from_pretrained(model_path)
    tok.padding_side = "left"
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    letter_ids = []
    for letter in LETTERS:
        ids = tok.encode(letter, add_special_tokens=False)
        if len(ids) != 1:
            raise SystemExit(f"'{letter}' tek token değil: {ids}")
        letter_ids.append(ids[0])
    model = AutoModelForCausalLM.from_pretrained(model_path, dtype=dtype)
    if args.adapter:
        from peft import PeftModel

        model = PeftModel.from_pretrained(model, args.adapter)
    model = model.to(device).eval()

    t0 = time.time()
    with open(pred_path, "a", encoding="utf-8") as f:
        for start in range(0, len(todo), args.batch_size):
            batch = todo[start : start + args.batch_size]
            texts = [
                tok.apply_chat_template(
                    [{"role": "user", "content": build_prompt(i)}],
                    tokenize=False, add_generation_prompt=True, enable_thinking=False,
                )
                for i in batch
            ]
            enc = tok(texts, return_tensors="pt", padding=True).to(device)
            with torch.no_grad():
                logits = model(**enc).logits[:, -1, :].float().cpu()
            for item, row in zip(batch, logits):
                scores = [row[i].item() for i in letter_ids]
                pred = pick(scores, len(item["choices"]))
                done[item["id"]] = pred
                record = {
                    "id": item["id"], "pred": pred, "answer": item["answer"],
                    "letter_scores": [round(s, 3) for s in scores[: len(item["choices"])]],
                    "top_token": tok.decode([int(row.argmax())]),
                }
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
            f.flush()
            n = min(start + args.batch_size, len(todo))
            if n % 80 == 0 or n == len(todo):
                print(f"{n}/{len(todo)} | {time.time() - t0:.0f} sn", file=sys.stderr, flush=True)

    result = summarize(items, done)
    for name, t in result["tasks"].items():
        print(f"{name:<12} {t['correct']:>4}/{t['n']:<4} = {t['acc']:.3f}  (şans {t['chance']:.3f})")
    print(f"ortalama     {result['mean']:.3f}  (şans {result['chance_mean']:.3f})")
    if args.limit:
        print("deneme koşusu: cetvel.json yazılmadı", file=sys.stderr)
        return 0
    result.update(
        {
            "prompt_version": PROMPT_VERSION, "model": args.model, "model_revision": revision,
            "adapter": args.adapter, "batch_size": args.batch_size, "device": device, "dtype": str(dtype), "code_commit": code_commit(),
            "torch": torch.__version__, "transformers": transformers.__version__, "data_sha256": digests,
        }
    )
    (run / "cetvel.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    stamp.unlink()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
