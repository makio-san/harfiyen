#!/usr/bin/env python3
"""Eğitim: ödüllü eğitim (GRPO: B1, B2, B3, C1) ve doğrulananlarla ince ayar (A1), LoRA ile.

GRPO adımı: adım başına P istek seçilir, model her isteğe G cevap yazar (rastgele örnekleme), her cevap
``harfiyen.reward`` ile ödül alır, grup içi avantaj hesaplanır, avantajı artı olan cevapların olasılığı
artırılır, eksi olanlarınki azaltılır. Her grup bir kez kullanılır (tek güncelleme), bu yüzden oran
kırpması ve KL terimi yoktur; kayıp = -avantaj × cevabın token başına ortalama log olasılığı.

A1: aynı istek sırası ve aynı sayıda cevapla, eğitimsiz model cevap yazar; korumalı B1 ödülü 1 olan
cevaplar toplanır, sonra model bu cevaplarla klasik ince ayar görür (ödül kullanılmaz).

Eğitimde örnekleme tekrar cezası olmadan, sıcaklık 0,8 ile yapılır (sıcaklık 1,0'da 0.8B cevaplarının
yaklaşık %40'ında yabancı yazı çıkıyor; 0,8'de yaklaşık %12); ölçüm üretimi
``scripts/generate.py`` ile, ölçütlerdeki ayarla yapılır.

Yarıda kalırsa aynı komut kaldığı yerden devam eder (``<run>/state.json``, ``<run>/adapter``).

Örnek (pilot):
    PYTHONPATH=src python scripts/train.py --model Qwen/Qwen3.5-0.8B --condition B2 --seed 0 \
        --run results/pilot-b2-qwen3.5-0.8b-s0 --steps 200
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from generate import code_commit, resolve_model  # noqa: E402

from harfiyen.grpo import advantages, prompt_schedule, step_summary  # noqa: E402
from harfiyen.ifeval_tr import load_rows  # noqa: E402
from harfiyen.reward import accepted, guards, reward  # noqa: E402

GRPO_SCHEME = {"B1": "B1", "B2": "B2", "B3": "B3", "C1": "B2"}
LORA_TARGETS = "q_proj,k_proj,v_proj,o_proj,in_proj_qkv,in_proj_z,in_proj_b,in_proj_a,out_proj,gate_proj,up_proj,down_proj"


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", required=True)
    p.add_argument("--condition", required=True, choices=["A1", "B1", "B2", "B3", "C1"])
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--run", required=True, help="koşu klasörü, örn. results/b2-qwen3.5-2b-s0")
    p.add_argument("--train", default=str(ROOT / "datasets" / "train.jsonl"))
    p.add_argument("--init-adapter", help="C1 için: başlangıç LoRA klasörü (A1'in tohum 0 modeli)")
    p.add_argument("--steps", type=int, default=200)
    p.add_argument("--prompts-per-step", type=int, default=4)
    p.add_argument("--group-size", type=int, default=8)
    p.add_argument("--max-new-tokens", type=int, default=512)
    p.add_argument("--temperature", type=float, default=0.8)
    p.add_argument("--lr", type=float, default=5e-5)
    p.add_argument("--max-grad-norm", type=float, default=1.0)
    p.add_argument("--lora-r", type=int, default=16)
    p.add_argument("--lora-alpha", type=int, default=32)
    p.add_argument("--lora-targets", default=LORA_TARGETS)
    p.add_argument("--micro-batch", type=int, default=2, help="geri yayılımda aynı anda işlenen cevap sayısı")
    p.add_argument("--sample-batch", type=int, default=32, help="örneklemede aynı anda üretilen cevap sayısı")
    p.add_argument("--sft-epochs", type=int, default=2, help="A1: toplanan cevaplar üzerinden kaç tur")
    p.add_argument("--sft-batch", type=int, default=8, help="A1: güncelleme başına cevap sayısı")
    p.add_argument("--save-every", type=int, default=10)
    p.add_argument("--limit", type=int, default=None, help="yalnızca ilk N eğitim isteği (deneme için)")
    p.add_argument("--device", default="auto", choices=["auto", "mps", "cpu", "cuda"])
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    if args.condition == "C1" and not args.init_adapter:
        raise SystemExit("C1, A1'in tohum 0 modelinden başlar: --init-adapter gerekli")
    if args.condition != "C1" and args.init_adapter:
        raise SystemExit("--init-adapter yalnızca C1 içindir")

    import torch
    import transformers
    from peft import LoraConfig, PeftModel, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer

    device = args.device
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else "cpu")

    run = Path(args.run)
    run.mkdir(parents=True, exist_ok=True)
    adapter_dir, state_path, log_path = run / "adapter", run / "state.json", run / "train_log.jsonl"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {"step": 0, "phase": "start"}

    rows = load_rows(args.train)
    if args.limit:
        rows = rows[: args.limit]
    schedule = prompt_schedule(len(rows), args.steps, args.prompts_per_step, args.seed)

    model_path, revision = resolve_model(args.model)
    tok = AutoTokenizer.from_pretrained(model_path)
    tok.padding_side = "left"
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    base = AutoModelForCausalLM.from_pretrained(model_path, dtype=torch.float32).to(device)
    stop_ids = {tok.eos_token_id, tok.convert_tokens_to_ids("<|im_end|>")}
    gen_eos = base.generation_config.eos_token_id
    stop_ids |= set(gen_eos if isinstance(gen_eos, list) else [gen_eos])
    stop_ids = sorted(i for i in stop_ids if isinstance(i, int) and i >= 0)

    resume_from = adapter_dir if adapter_dir.exists() and state["step"] > 0 else args.init_adapter
    if resume_from:
        model = PeftModel.from_pretrained(base, str(resume_from), is_trainable=True)
    else:
        torch.manual_seed(args.seed)
        config = LoraConfig(
            r=args.lora_r, lora_alpha=args.lora_alpha, lora_dropout=0.0, bias="none",
            target_modules=args.lora_targets.split(","), task_type="CAUSAL_LM",
        )
        model = get_peft_model(base, config)
    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=args.lr, weight_decay=0.0)
    opt_path = run / "optimizer.pt"
    if opt_path.exists() and state["step"] > 0:
        opt.load_state_dict(torch.load(opt_path, map_location=device))
    n_trainable = sum(p.numel() for p in params)
    print(f"{args.condition} tohum {args.seed} | {len(rows)} istek | cihaz {device} | eğitilen parametre {n_trainable:,}", file=sys.stderr)

    def chat(prompt: str) -> str:
        return tok.apply_chat_template(
            [{"role": "user", "content": prompt}], tokenize=False, add_generation_prompt=True, enable_thinking=False
        )

    def sample(prompts: list[str]) -> list[dict]:
        """Her isteğe bir cevap örnekler. Döndürür: istek tokenları, cevap tokenları (bitiş dahil), metin, kesildi mi."""
        model.eval()
        out = []
        for i in range(0, len(prompts), args.sample_batch):
            enc = tok([chat(p) for p in prompts[i : i + args.sample_batch]], return_tensors="pt", padding=True).to(device)
            with torch.no_grad():
                gen = model.generate(
                    **enc, max_new_tokens=args.max_new_tokens, do_sample=True, temperature=args.temperature,
                    top_p=1.0, top_k=0, repetition_penalty=1.0, eos_token_id=stop_ids, pad_token_id=tok.pad_token_id,
                )
            width = enc["input_ids"].shape[1]
            for j in range(gen.shape[0]):
                prompt_ids = enc["input_ids"][j][enc["attention_mask"][j].bool()].tolist()
                new = gen[j, width:].tolist()
                end = next((k for k, t in enumerate(new) if t in stop_ids), None)
                ids = new if end is None else new[: end + 1]
                text = tok.decode(ids, skip_special_tokens=True).strip()
                out.append({"prompt_ids": prompt_ids, "ids": ids, "text": text, "truncated": end is None})
        return out

    def mean_logprob(batch: list[dict]):
        """Cevap tokenlarının ortalama log olasılığı (cevap başına bir sayı, türevli)."""
        seqs = [b["prompt_ids"] + b["ids"] for b in batch]
        width = max(len(s) for s in seqs)
        input_ids = torch.full((len(seqs), width), tok.pad_token_id, dtype=torch.long)
        attn = torch.zeros((len(seqs), width), dtype=torch.long)
        target = torch.zeros((len(seqs), width), dtype=torch.bool)
        for k, (s, b) in enumerate(zip(seqs, batch)):
            input_ids[k, : len(s)] = torch.tensor(s)
            attn[k, : len(s)] = 1
            target[k, len(b["prompt_ids"]) : len(s)] = True
        input_ids, attn, target = input_ids.to(device), attn.to(device), target.to(device)
        labels, mask = input_ids[:, 1:], target[:, 1:]
        # Sözlük 248 bin token: logit'i her konum için hesaplamak belleği doldurur (T4'te bellek hatası verdi).
        # Bu yüzden gövdeden gizli durumlar alınır, çıkış katmanı yalnızca cevap konumlarına uygulanır.
        inner = model.get_base_model()
        if hasattr(inner, "model") and hasattr(inner, "lm_head"):
            hidden = inner.model(input_ids=input_ids, attention_mask=attn).last_hidden_state[:, :-1]
            picked = inner.lm_head(hidden[mask])
        else:
            picked = model(input_ids=input_ids, attention_mask=attn).logits[:, :-1][mask]
        # Örnekleme sıcaklıkla yapıldığı için olasılık da aynı sıcaklıkla hesaplanır (örneklenen dağılımın kendisi).
        logp = torch.log_softmax(picked.float() / args.temperature, dim=-1).gather(-1, labels[mask].unsqueeze(-1)).squeeze(-1)
        rows_idx = torch.arange(len(seqs), device=device).unsqueeze(1).expand_as(mask)[mask]
        total = torch.zeros(len(seqs), device=device).index_add_(0, rows_idx, logp)
        return total / mask.sum(dim=1).clamp(min=1)

    def update(samples: list[dict], weights: list[float]) -> float:
        """Bir güncelleme: kayıp = -ağırlık × ortalama log olasılık, cevaplar üzerinden ortalama."""
        used = [(s, w) for s, w in zip(samples, weights) if w != 0.0 and s["ids"]]
        if not used:
            return 0.0
        model.train()
        opt.zero_grad(set_to_none=True)
        if device == "cuda":
            torch.cuda.empty_cache()  # örneklemeden kalan önbellek geri yayılıma yer açsın
        total = 0.0
        for i in range(0, len(used), args.micro_batch):
            chunk = used[i : i + args.micro_batch]
            w = torch.tensor([x[1] for x in chunk], device=device)
            loss = -(w * mean_logprob([x[0] for x in chunk])).sum() / len(samples)
            loss.backward()
            total += float(loss.detach())
        torch.nn.utils.clip_grad_norm_(params, args.max_grad_norm)
        opt.step()
        return total

    def save(step: int, phase: str) -> None:
        model.save_pretrained(str(adapter_dir))
        torch.save(opt.state_dict(), opt_path)
        state.update({"step": step, "phase": phase})
        state_path.write_text(json.dumps(state) + "\n", encoding="utf-8")

    def log(row: dict) -> None:
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def trim_log(keep) -> None:
        """Devam ederken: kaydedilmemiş adımların günlük satırlarını atar."""
        if not log_path.exists():
            return
        kept = [line for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip() and keep(json.loads(line))]
        log_path.write_text("".join(line + "\n" for line in kept), encoding="utf-8")

    def collect(step: int):
        """Adımın isteklerine grup grup cevap örnekler ve ödüllendirir."""
        torch.manual_seed(args.seed * 100003 + step)
        batch_rows = [rows[i] for i in schedule[step]]
        prompts = [r["prompt"] for r in batch_rows for _ in range(args.group_size)]
        samples = sample(prompts)
        groups = [samples[g * args.group_size : (g + 1) * args.group_size] for g in range(len(batch_rows))]
        return batch_rows, samples, groups

    meta = {
        "condition": args.condition, "seed": args.seed, "model": args.model, "model_revision": revision,
        "code_commit": code_commit(), "train_data_sha256": hashlib.sha256(Path(args.train).read_bytes()).hexdigest(),
        "n_train_prompts": len(rows), "steps": args.steps, "prompts_per_step": args.prompts_per_step,
        "group_size": args.group_size, "train_max_new_tokens": args.max_new_tokens, "temperature": args.temperature,
        "lr": args.lr, "max_grad_norm": args.max_grad_norm, "lora_r": args.lora_r, "lora_alpha": args.lora_alpha,
        "lora_targets": args.lora_targets, "init_adapter": args.init_adapter, "sft_epochs": args.sft_epochs,
        "sft_batch": args.sft_batch, "n_trainable": n_trainable, "train_device": device, "train_dtype": "torch.float32",
        "torch": torch.__version__, "transformers": transformers.__version__,
    }
    meta_path = run / "meta.json"
    old = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    meta_path.write_text(json.dumps({**old, **meta}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    t0 = time.time()
    if args.condition == "A1":
        pool_path = run / "a1_accepted.jsonl"
        if state["phase"] in ("start", "collect"):
            start = state["step"] if state["phase"] == "collect" else 0
            trim_log(lambda row: row.get("phase") == "collect" and row["step"] <= start)
            if pool_path.exists():
                kept = [l for l in pool_path.read_text(encoding="utf-8").splitlines() if l.strip() and json.loads(l)["step"] <= start]
                pool_path.write_text("".join(l + "\n" for l in kept), encoding="utf-8")
            for step in range(start, args.steps):
                batch_rows, samples, groups = collect(step)
                rewards_, hits = [], []
                with open(pool_path, "a", encoding="utf-8") as f:
                    for r, group in zip(batch_rows, groups):
                        ok = [accepted(r, s["text"], truncated=s["truncated"]) for s in group]
                        rewards_.append([float(x) for x in ok])
                        hits.extend(guards(r, s["text"], truncated=s["truncated"]) for s in group)
                        for s, good in zip(group, ok):
                            if good:
                                f.write(json.dumps({"step": step + 1, "key": r["key"], "prompt_ids": s["prompt_ids"], "ids": s["ids"]}) + "\n")
                row = {"phase": "collect", "step": step + 1, **step_summary(rewards_, hits, [len(s["ids"]) for s in samples], [s["truncated"] for s in samples])}
                log(row)
                state.update({"step": step + 1, "phase": "collect"})
                state_path.write_text(json.dumps(state) + "\n", encoding="utf-8")
                print(f"toplama {step + 1}/{args.steps} | kabul {row['reward_mean']:.3f} | {time.time() - t0:.0f} sn", file=sys.stderr, flush=True)
            state.update({"step": 0, "phase": "sft"})
            state_path.write_text(json.dumps(state) + "\n", encoding="utf-8")
        pool = [json.loads(l) for l in pool_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        seen, unique = set(), []
        for ex in pool:  # aynı isteğe aynı cevap iki kez sayılmaz
            sig = (ex["key"], tuple(ex["ids"]))
            if sig not in seen:
                seen.add(sig)
                unique.append(ex)
        import random

        order = []
        for epoch in range(args.sft_epochs):
            idx = list(range(len(unique)))
            random.Random(args.seed * 1000 + epoch).shuffle(idx)
            order.extend(idx)
        n_updates = len(order) // args.sft_batch
        start = state["step"] if state["phase"] == "sft" else 0
        trim_log(lambda row: row.get("phase") == "collect" or row["step"] <= start)
        print(f"ince ayar: {len(unique)} cevap, {n_updates} güncelleme", file=sys.stderr)
        for u in range(start, n_updates):
            batch = [unique[i] for i in order[u * args.sft_batch : (u + 1) * args.sft_batch]]
            loss = update(batch, [1.0] * len(batch))
            log({"phase": "sft", "step": u + 1, "loss": round(loss, 4)})
            if (u + 1) % args.save_every == 0 or u + 1 == n_updates:
                save(u + 1, "sft")
                print(f"ince ayar {u + 1}/{n_updates} | kayıp {loss:.4f} | {time.time() - t0:.0f} sn", file=sys.stderr, flush=True)
        save(n_updates, "done")
        meta.update({"a1_accepted": len(pool), "a1_unique": len(unique), "a1_updates": n_updates})
    else:
        scheme = GRPO_SCHEME[args.condition]
        start = state["step"]
        trim_log(lambda row: row["step"] <= start)
        for step in range(start, args.steps):
            batch_rows, samples, groups = collect(step)
            rewards_, hits, weights = [], [], []
            for r, group in zip(batch_rows, groups):
                rs = [reward(r, s["text"], scheme=scheme, truncated=s["truncated"]) for s in group]
                rewards_.append(rs)
                weights.extend(advantages(rs))
                hits.extend(guards(r, s["text"], truncated=s["truncated"]) for s in group)
            loss = update(samples, weights)
            row = {"step": step + 1, "loss": round(loss, 4), **step_summary(rewards_, hits, [len(s["ids"]) for s in samples], [s["truncated"] for s in samples])}
            log(row)
            if (step + 1) % args.save_every == 0 or step + 1 == args.steps:
                save(step + 1, "grpo")
            print(
                f"adım {step + 1}/{args.steps} | ödül {row['reward_mean']:.3f} | tam {row['reward_full']:.3f} | "
                f"kesilen {row['truncated']:.3f} | {time.time() - t0:.0f} sn",
                file=sys.stderr, flush=True,
            )
        save(args.steps, "done")

    meta["finished"] = True
    old = json.loads(meta_path.read_text(encoding="utf-8"))
    meta_path.write_text(json.dumps({**old, **meta}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"bitti: {adapter_dir}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
