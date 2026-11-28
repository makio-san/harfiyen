"""bezir/IFEval_tr için puanlayıcı.

Not: veri kartında resmî puanlama kodu için "Repository: COMING SOON" yazıyor. Bu uyarlama
IFEval'in mantığını izler (strict/loose, istek ve kural düzeyi) ama resmî kodla birebir aynı
olduğu doğrulanmadı; buradaki sayıları başkalarının sayılarıyla doğrudan karşılaştırma.

Kullanım:
    python scripts/fetch_ifeval_tr.py
    python -m harfiyen.ifeval_tr --responses cevaplar.jsonl --mode tr
    (cevaplar.jsonl her satırda {"key": "1000", "response": "..."} içerir)
"""

from __future__ import annotations

import argparse
import ast
import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field

from .constraints import check, clean_kwargs
from .stats import bootstrap_ci


def _literal(value):
    return ast.literal_eval(value) if isinstance(value, str) else value


def parse_row(raw: Mapping) -> dict:
    """Ham satırı (kural listesi ve kwargs metin olarak da gelebilir) temiz biçime çevirir."""
    ids = list(_literal(raw["instruction_id_list"]))
    kws = list(_literal(raw["kwargs"]))
    if len(ids) != len(kws):
        raise ValueError(f"{raw.get('key')}: kural ve kwargs sayıları eşit değil")
    return {
        "key": str(raw["key"]),
        "prompt": raw["prompt"],
        "instruction_id_list": ids,
        "kwargs": [clean_kwargs(k) for k in kws],
    }


def load_rows(path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [parse_row(json.loads(line)) for line in f if line.strip()]


def load_responses(path) -> dict[str, str]:
    out: dict[str, str] = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                d = json.loads(line)
                out[str(d["key"])] = d["response"]
    return out


def loose_variants(response: str) -> list[str]:
    """IFEval'in "loose" ölçümü: ilk/son satırı ve '*' işaretlerini atarak denenen biçimler."""
    lines = response.split("\n")
    base = [
        response,
        "\n".join(lines[1:]).strip(),
        "\n".join(lines[:-1]).strip(),
        "\n".join(lines[1:-1]).strip(),
    ]
    return base + [v.replace("*", "") for v in base]


@dataclass
class Report:
    mode: str
    n_prompts: int
    n_instructions: int
    prompt_strict: float
    prompt_loose: float
    instruction_strict: float
    instruction_loose: float
    by_id: dict[str, dict[str, float]] = field(default_factory=dict)
    prompt_strict_flags: list[bool] = field(default_factory=list)
    prompt_loose_flags: list[bool] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def score(rows: Sequence[Mapping], responses: Mapping[str, str], *, mode: str = "tr") -> Report:
    missing = [r["key"] for r in rows if r["key"] not in responses]
    if missing:
        raise KeyError(f"{len(missing)} istek için cevap yok (ilk 5: {missing[:5]})")

    strict_prompt: list[bool] = []
    loose_prompt: list[bool] = []
    n_inst = inst_strict = inst_loose = 0
    per_id: dict[str, list[int]] = {}

    for row in rows:
        response = responses[row["key"]]
        variants = [v for v in loose_variants(response) if v.strip()]
        s_flags: list[bool] = []
        l_flags: list[bool] = []
        for cid, kw in zip(row["instruction_id_list"], row["kwargs"]):
            s = bool(response.strip()) and check(cid, response, kw, mode=mode)
            l = any(check(cid, v, kw, mode=mode) for v in variants)
            s_flags.append(s)
            l_flags.append(l)
            stats = per_id.setdefault(cid, [0, 0, 0])
            stats[0] += 1
            stats[1] += s
            stats[2] += l
        strict_prompt.append(all(s_flags))
        loose_prompt.append(all(l_flags))
        n_inst += len(s_flags)
        inst_strict += sum(s_flags)
        inst_loose += sum(l_flags)

    return Report(
        mode=mode,
        n_prompts=len(rows),
        n_instructions=n_inst,
        prompt_strict=sum(strict_prompt) / len(rows),
        prompt_loose=sum(loose_prompt) / len(rows),
        instruction_strict=inst_strict / n_inst,
        instruction_loose=inst_loose / n_inst,
        by_id={
            cid: {"n": n, "strict": s / n, "loose": l / n} for cid, (n, s, l) in sorted(per_id.items())
        },
        prompt_strict_flags=strict_prompt,
        prompt_loose_flags=loose_prompt,
    )


def format_report(rep: Report) -> str:
    lo, hi = bootstrap_ci(rep.prompt_strict_flags)
    lines = [
        f"mod: {rep.mode} | istek: {rep.n_prompts} | kural: {rep.n_instructions}",
        f"istek düzeyi   strict: {rep.prompt_strict:.3f}  (bootstrap %95: {lo:.3f}-{hi:.3f})",
        f"istek düzeyi   loose : {rep.prompt_loose:.3f}",
        f"kural düzeyi   strict: {rep.instruction_strict:.3f}",
        f"kural düzeyi   loose : {rep.instruction_loose:.3f}",
        "",
        "kural türüne göre (n, strict, loose):",
    ]
    for cid, d in rep.by_id.items():
        lines.append(f"  {cid:<48} {int(d['n']):>3}  {d['strict']:.3f}  {d['loose']:.3f}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="IFEval-TR puanlayıcısı")
    p.add_argument("--data", default="data/ifeval_tr.jsonl")
    p.add_argument("--responses", required=True, help='JSONL: her satırda {"key": ..., "response": ...}')
    p.add_argument("--mode", choices=["tr", "naive"], default="tr")
    p.add_argument("--out", help="raporu JSON olarak buraya yaz")
    args = p.parse_args(argv)

    rep = score(load_rows(args.data), load_responses(args.responses), mode=args.mode)
    print(format_report(rep))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(rep.to_dict(), f, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
