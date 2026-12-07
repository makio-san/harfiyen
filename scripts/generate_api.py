#!/usr/bin/env python3
"""Barındırılan bir modelden (OpenAI uyumlu API) IFEval-TR isteklerine cevap üretir.

Qwen4-35B-A3B gibi Mac'te çalışmayan modelleri ölçmek için. Yalnızca standart kütüphane
kullanır. API anahtarı ortam değişkeninden okunur; hiçbir yere yazılmaz ve basılmaz.
Yarıda kalırsa aynı komut kaldığı yerden devam eder.

Dışarıya giden veri: yalnızca IFEval-TR istek metinleri (herkese açık veri seti).

Örnek (OpenRouter):
    export OPENROUTER_API_KEY=...          # anahtarı sen tanımlarsın
    PYTHONPATH=src .venv/bin/python scripts/generate_api.py \
        --model qwen/qwen4-35b-a3b --run results/a0-qwen4-35b-a3b-api --limit 5

Not: API'nin üretim ayarı yerel ayarla birebir aynı olmayabilir (tekrar cezası, düşünme
modu sağlayıcıya göre değişir). Gönderilen ayarlar ve dönen model adı meta.json'a yazılır.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from harfiyen.ifeval_tr import load_rows  # noqa: E402

RETRY_STATUS = {408, 429, 500, 502, 503, 504}


def load_done(path: Path) -> dict[str, dict]:
    done: dict[str, dict] = {}
    if path.exists():
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    d = json.loads(line)
                    done[str(d["key"])] = d
    return done


def build_body(model: str, prompt: str, args: argparse.Namespace) -> dict:
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "max_tokens": args.max_tokens,
    }
    if args.repetition_penalty is not None:
        body["repetition_penalty"] = args.repetition_penalty
    body.update(json.loads(args.extra_body))
    return body


def call(url: str, key: str, body: dict, *, retries: int, timeout: float) -> dict:
    data = json.dumps(body).encode("utf-8")
    for attempt in range(retries + 1):
        req = urllib.request.Request(
            url, data=data, headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:300]
            if e.code not in RETRY_STATUS or attempt == retries:
                raise RuntimeError(f"API hatası {e.code}: {detail}") from None
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt == retries:
                raise RuntimeError(f"bağlantı hatası: {e}") from None
        time.sleep(min(60, 2 ** attempt * 2))
    raise RuntimeError("ulaşılamaz")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="API üzerinden IFEval-TR cevap üretimi")
    p.add_argument("--model", required=True, help="sağlayıcıdaki model adı, örn. qwen/qwen4-35b-a3b")
    p.add_argument("--run", required=True, help="koşu klasörü, örn. results/a0-qwen4-35b-a3b-api")
    p.add_argument("--condition", default="A0")
    p.add_argument("--base-url", default="https://openrouter.ai/api/v1")
    p.add_argument("--key-env", default="OPENROUTER_API_KEY", help="API anahtarını taşıyan ortam değişkeni")
    p.add_argument("--data", default=str(ROOT / "data" / "ifeval_tr.jsonl"))
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--max-tokens", type=int, default=1024)
    p.add_argument("--repetition-penalty", type=float, default=1.1)
    p.add_argument(
        "--extra-body",
        default='{"reasoning": {"enabled": false}}',
        help='isteğe eklenecek JSON; düşünme modunu kapatmak için (Alibaba: {"enable_thinking": false})',
    )
    p.add_argument("--retries", type=int, default=5)
    p.add_argument("--timeout", type=float, default=300)
    args = p.parse_args(argv)

    key = os.environ.get(args.key_env)
    if not key:
        print(f"DURDURULDU: {args.key_env} ortam değişkeni tanımlı değil", file=sys.stderr)
        return 2

    run = Path(args.run)
    run.mkdir(parents=True, exist_ok=True)
    out_path = run / "ifeval_tr.responses.jsonl"
    rows = load_rows(args.data)
    if args.limit:
        rows = rows[: args.limit]
    done = load_done(out_path)
    todo = [r for r in rows if r["key"] not in done]
    print(f"{len(rows)} istek, {len(done)} hazır, {len(todo)} üretilecek", file=sys.stderr)

    url = args.base_url.rstrip("/") + "/chat/completions"
    returned_models: set[str] = set()
    with open(out_path, "a", encoding="utf-8") as f:
        for i, r in enumerate(todo, 1):
            resp = call(url, key, build_body(args.model, r["prompt"], args), retries=args.retries, timeout=args.timeout)
            choice = resp["choices"][0]
            usage = resp.get("usage") or {}
            if resp.get("model"):
                returned_models.add(resp["model"])
            record = {
                "key": r["key"],
                "response": (choice["message"].get("content") or "").strip(),
                "finish_reason": choice.get("finish_reason"),
                "prompt_tokens": usage.get("prompt_tokens"),
                "completion_tokens": usage.get("completion_tokens"),
            }
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
            f.flush()
            print(f"{i}/{len(todo)}", file=sys.stderr, flush=True)

    records = list(load_done(out_path).values())
    meta_path = run / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    meta.update(
        {
            "condition": args.condition,
            "model": args.model,
            "seed": None,
            "source": "api",
            "base_url": args.base_url,
            "returned_models": sorted(set(meta.get("returned_models", [])) | returned_models),
            "decoding": "temperature 0",
            "repetition_penalty": args.repetition_penalty,
            "extra_body": json.loads(args.extra_body),
            "max_tokens": args.max_tokens,
            "n_responses": len(records),
            "n_truncated": sum(1 for d in records if d.get("finish_reason") == "length"),
            "n_empty": sum(1 for d in records if not d["response"]),
            "prompt_tokens": sum(d.get("prompt_tokens") or 0 for d in records),
            "completion_tokens": sum(d.get("completion_tokens") or 0 for d in records),
        }
    )
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"bitti: {meta['n_responses']} cevap, {meta['n_truncated']} kesildi, {meta['n_empty']} boş | "
        f"token: girdi {meta['prompt_tokens']}, çıktı {meta['completion_tokens']}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
