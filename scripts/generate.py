#!/usr/bin/env python3
"""Bir modelden IFEval-TR isteklerine cevap üretir (taban ölçümü, A0).

Açgözlü (rastgelesiz) üretim, tekrar cezası 1.1, düşünme modu kapalı. Çıktı her satırda {"key", "response"}
içeren bir JSONL'dir; yarıda kalırsa aynı komut kaldığı yerden devam eder. Koşu klasörüne
meta.json yazar (koşul, model, sürüm, ayarlar, kesilen cevap sayısı).

Örnek:
    PYTHONPATH=src .venv/bin/python scripts/generate.py \
        --model Qwen/Qwen3.5-0.8B --run results/a0-qwen3.5-0.8b --limit 5
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from harfiyen.ifeval_tr import load_responses, load_rows  # noqa: E402


def load_done(path: Path) -> dict[str, str]:
    return load_responses(path) if path.exists() else {}


def code_commit() -> str | None:
    """Üretimin hangi kod sürümüyle yapıldığını kaydetmek için git commit kimliği."""
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() or None


def resolve_model(name: str) -> tuple[str, str | None]:
    """Modeli Hub'dan indirir; (yerel yol, sürüm kimliği) döndürür. Yerel klasörse sürüm bilinmez."""
    if Path(name).exists():
        return name, None
    from huggingface_hub import snapshot_download

    path = snapshot_download(name)
    return path, Path(path).name


def main() -> int:
    p = argparse.ArgumentParser(description="IFEval-TR için cevap üretimi")
    p.add_argument("--model", required=True)
    p.add_argument("--run", required=True, help="koşu klasörü, örn. results/a0-qwen3.5-0.8b")
    p.add_argument("--condition", default="A0")
    p.add_argument("--data", default=str(ROOT / "data" / "ifeval_tr.jsonl"))
    p.add_argument("--limit", type=int, default=None, help="yalnızca ilk N istek (deneme için)")
    p.add_argument("--adapter", help="eğitilmiş LoRA ağırlıklarının klasörü")
    p.add_argument("--test", default="ifeval_tr", help="test adı; cevaplar <run>/<test>.responses.jsonl olur")
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--max-new-tokens", type=int, default=1024)
    p.add_argument("--repetition-penalty", type=float, default=1.1)
    p.add_argument("--device", default="auto", choices=["auto", "mps", "cpu", "cuda"])
    p.add_argument("--dtype", default="auto", choices=["auto", "bfloat16", "float16", "float32"])
    args = p.parse_args()

    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer

    device = args.device
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else "cpu")
    if args.dtype == "auto":
        dtype = torch.bfloat16 if device == "mps" else torch.float32  # cuda: float32 (ölçütlerdeki üretim ortamı)
    else:
        dtype = getattr(torch, args.dtype)

    run = Path(args.run)
    run.mkdir(parents=True, exist_ok=True)
    out_path = run / f"{args.test}.responses.jsonl"
    data_digest = hashlib.sha256(Path(args.data).read_bytes()).hexdigest()

    rows = load_rows(args.data)
    if args.limit:
        rows = rows[: args.limit]
    done = load_done(out_path)
    todo = [r for r in rows if r["key"] not in done]
    print(f"{len(rows)} istek, {len(done)} hazır, {len(todo)} üretilecek | cihaz {device}, {dtype}", file=sys.stderr)

    model_path, revision = resolve_model(args.model)
    tok = AutoTokenizer.from_pretrained(model_path)
    tok.padding_side = "left"
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(model_path, dtype=dtype).to(device)
    if args.adapter:
        from peft import PeftModel

        model = PeftModel.from_pretrained(model, args.adapter).merge_and_unload()
    model.eval()

    truncated = 0
    t0 = time.time()
    n_tokens = 0
    with open(out_path, "a", encoding="utf-8") as f:
        for i in range(0, len(todo), args.batch_size):
            batch = todo[i : i + args.batch_size]
            texts = [
                tok.apply_chat_template(
                    [{"role": "user", "content": r["prompt"]}],
                    tokenize=False,
                    add_generation_prompt=True,
                    enable_thinking=False,
                )
                for r in batch
            ]
            enc = tok(texts, return_tensors="pt", padding=True).to(device)
            with torch.no_grad():
                gen = model.generate(
                    **enc, max_new_tokens=args.max_new_tokens, do_sample=False,
                    repetition_penalty=args.repetition_penalty, pad_token_id=tok.pad_token_id
                )
            new = gen[:, enc["input_ids"].shape[1] :]
            for r, ids in zip(batch, new):
                ids = ids[ids != tok.pad_token_id]
                n_tokens += len(ids)
                cut = len(ids) >= args.max_new_tokens
                truncated += cut
                text = tok.decode(ids, skip_special_tokens=True).strip()
                record = {"key": r["key"], "response": text, "n_tokens": len(ids), "truncated": cut}
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
            f.flush()
            elapsed = time.time() - t0
            print(
                f"{min(i + args.batch_size, len(todo))}/{len(todo)} | {elapsed:.0f} sn | {n_tokens / elapsed:.1f} token/sn",
                file=sys.stderr,
                flush=True,
            )

    meta_path = run / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    env = {
        "code_commit": code_commit(),
        "model": args.model,
        "model_revision": revision,
        "seed": None,
        "decoding": "greedy",
        "repetition_penalty": args.repetition_penalty,
        "enable_thinking": False,
        "max_new_tokens": args.max_new_tokens,
        "device": device,
        "dtype": str(dtype),
        "batch_size": args.batch_size,
        "torch": torch.__version__,
        "transformers": transformers.__version__,
    }
    tests = meta.get("tests", {})
    prev = tests.get(args.test, {})
    tests[args.test] = {
        **env,
        "data_sha256": data_digest,
        "adapter": args.adapter,
        "n_responses": len(load_done(out_path)),
        "truncated": prev.get("truncated", 0) + truncated,
    }
    meta["tests"] = tests
    # Koşunun üst düzey bilgisi ilk testle (ya da ifeval_tr ile) yazılır; sonraki testler onu ezmez.
    if args.test == "ifeval_tr" or "condition" not in meta:
        meta.update(
            {
                "condition": args.condition,
                **env,
                "n_responses": tests[args.test]["n_responses"],
                "truncated_this_session": meta.get("truncated_this_session", 0) + truncated,
            }
        )
    else:
        for key, value in env.items():  # eğitim betiğinin yazdığı meta'da üretim ortamı yoksa tamamla
            meta.setdefault(key, value)
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"bitti ({args.test}): {tests[args.test]['n_responses']} cevap, bu oturumda {truncated} kesildi", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
