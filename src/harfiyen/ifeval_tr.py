"""bezir/IFEval_tr için puanlayıcı.

Not: veri kartında resmî puanlama kodu için "Repository: COMING SOON" yazıyor. Bu uyarlama
IFEval'in mantığını izler (strict/loose, istek ve kural düzeyi) ama resmî kodla birebir aynı
olduğu doğrulanmadı; buradaki sayıları başkalarının sayılarıyla doğrudan karşılaştırma.

Kullanım:
    python scripts/fetch_ifeval_tr.py
    python -m harfiyen.ifeval_tr --responses cevaplar.jsonl --run results/<koşu>
    python -m harfiyen.ifeval_tr --responses deneme.jsonl --adhoc        (koşusuz deneme)
    (cevaplar.jsonl her satırda {"key": "1000", "response": "..."} içerir)

IFEval-TR bir son ölçüm testidir: eğitilmiş koşuların cevapları yalnızca --final ile ve
ölçütler kilitliyken puanlanır; her puanlama results/test_erisim_gunlugu.jsonl'a yazılır.
"""

from __future__ import annotations

import argparse
import ast
import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .constraints import check, clean_kwargs
from .gates import (
    DEFAULT_CRITERIA,
    DEFAULT_RESULTS,
    GateError,
    check_data,
    guard_scoring,
    load_criteria,
    log_event,
    sha256_file,
)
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


def unique_keys(keys: Sequence[str]) -> list[str]:
    """Tekrar eden anahtarları sırayla ayırır: ikinci "1220" -> "1220#2".

    bezir/IFEval_tr'de dört anahtar (1220, 1287, 5050, 5084) ikişer farklı istekte kullanılmış.
    Cevaplar anahtarla eşlendiği için ayırmazsak bir isteğe diğerinin cevabı puanlanır.
    """
    seen: dict[str, int] = {}
    out = []
    for k in keys:
        seen[k] = seen.get(k, 0) + 1
        out.append(k if seen[k] == 1 else f"{k}#{seen[k]}")
    return out


def load_rows(path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        rows = [parse_row(json.loads(line)) for line in f if line.strip()]
    for row, key in zip(rows, unique_keys([r["key"] for r in rows])):
        row["key"] = key
    return rows


def load_response_records(path) -> list[dict]:
    """Cevap dosyasının satırları; tekrar eden anahtarlar load_rows ile aynı kuralla ayrılır."""
    with open(path, encoding="utf-8") as f:
        records = [json.loads(line) for line in f if line.strip()]
    for rec, key in zip(records, unique_keys([str(r["key"]) for r in records])):
        rec["key"] = key
    return records


def load_responses(path) -> dict[str, str]:
    return {rec["key"]: rec["response"] for rec in load_response_records(path)}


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
    prompt_keys: list[str] = field(default_factory=list)
    prompt_strict_flags: list[bool] = field(default_factory=list)
    prompt_loose_flags: list[bool] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def score(rows: Sequence[Mapping], responses: Mapping[str, str], *, mode: str = "tr") -> Report:
    missing = [r["key"] for r in rows if r["key"] not in responses]
    if missing:
        raise KeyError(f"{len(missing)} istek için cevap yok (ilk 5: {missing[:5]})")

    keys: list[str] = []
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
        keys.append(row["key"])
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
        prompt_keys=keys,
        prompt_strict_flags=strict_prompt,
        prompt_loose_flags=loose_prompt,
    )


def format_report(rep: Report, exclude: set[str] | None = None) -> str:
    lo, hi = bootstrap_ci(rep.prompt_strict_flags)
    lines = [
        f"mod: {rep.mode} | istek: {rep.n_prompts} | kural: {rep.n_instructions}",
        f"istek düzeyi   strict (tümü): {rep.prompt_strict:.3f}  (bootstrap %95: {lo:.3f}-{hi:.3f})",
    ]
    kept = [f for k, f in zip(rep.prompt_keys, rep.prompt_strict_flags) if k not in (exclude or set())]
    if exclude and kept and len(kept) < rep.n_prompts:
        lo2, hi2 = bootstrap_ci(kept)
        lines.append(
            f"istek düzeyi   strict ({len(kept)} istek, birincil): {sum(kept) / len(kept):.3f}  "
            f"(bootstrap %95: {lo2:.3f}-{hi2:.3f})"
        )
    lines += [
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
    p.add_argument("--test", default="ifeval_tr", help="test adı: rapor dosyası, kilit ve veri özeti denetimi için")
    p.add_argument("--run", help="koşu klasörü (results/<ad>, içinde meta.json); rapor <run>/<test>.report.json olur")
    p.add_argument("--out", help="raporu bu yola yaz (--run yerine)")
    p.add_argument("--final", action="store_true", help="son ölçüm: A0 dışındaki koşular için kilit ister")
    p.add_argument("--adhoc", action="store_true", help="koşusuz deneme puanlaması (günlüğe yazılır)")
    p.add_argument("--criteria", default=str(DEFAULT_CRITERIA))
    p.add_argument("--results-root", default=str(DEFAULT_RESULTS))
    args = p.parse_args(argv)

    criteria = load_criteria(args.criteria)
    final_test = args.test in criteria["final_only_tests"]
    try:
        if final_test and not args.run and not args.adhoc:
            raise GateError(
                f"'{args.test}' son ölçüm testi: --run results/<koşu> ver ya da koşusuz deneme için --adhoc kullan"
            )
        data_digest = check_data(args.test, args.data, criteria)
        run = guard_scoring(args.test, args.run, args.final, criteria)
    except GateError as e:
        print(f"DURDURULDU: {e}")
        return 2

    rep = score(load_rows(args.data), load_responses(args.responses), mode=args.mode)
    exclude = set(criteria.get("exclude_keys", {}).get(args.test, []))
    print(format_report(rep, exclude=exclude))

    out = args.out or (str(Path(args.run) / f"{args.test}.report.json") if args.run else None)
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            json.dump(rep.to_dict(), f, ensure_ascii=False, indent=2)
    if final_test:
        log_event(
            args.results_root,
            {
                "kind": "puanlama",
                "test": args.test,
                "criteria_version": criteria["version"],
                "run": run.name if run else None,
                "condition": run.condition if run else None,
                "adhoc": args.adhoc,
                "final": args.final,
                "responses": args.responses,
                "responses_sha256": sha256_file(args.responses),
                "data_sha256": data_digest,
                "mode": args.mode,
                "prompt_strict": rep.prompt_strict,
            },
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
