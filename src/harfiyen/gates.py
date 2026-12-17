"""Başarı eşiklerinin makinece denetimi.

Ölçütler: docs/basari-olcutleri.md (insan için) ve config/gates.json (kod için); ikisi aynı
sayıları taşır. Bir koşu (run) klasörü results/<ad>/ şunları barındırır:

    meta.json            {"condition": "A0", "model": "Qwen/Qwen3.5-0.8B", "seed": null}
    <test>.report.json   python -m harfiyen.ifeval_tr --run results/<ad> çıktısı
    cetvel.json          {"mean": 0.61}                          bilgi kaybı için
    audit.json           {"n": 152, "agree": 148, "n_prompts": 100}  elle denetim için

Koddan zorlanan kurallar:
  * Son ölçüm testleri (final_only_tests) eğitilmiş koşular için yalnızca --final ile ve
    ölçütler kilitliyken puanlanır ve karşılaştırılır; ara kararlar geliştirme seti (dev) ile.
  * Son ölçüm testindeki her puanlama ve karşılaştırma results/test_erisim_gunlugu.jsonl
    dosyasına eklenir.
  * Test verisinin SHA-256 özeti config'dekinden farklıysa puanlama durur.

Kullanım:
    python -m harfiyen.gates status
    python -m harfiyen.gates compare --test dev --base results/a0 --trained results/b2-s0 results/b2-s1
    python -m harfiyen.gates compare --test ifeval_tr --final --base ... --trained ...
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .stats import paired_bootstrap_diff

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CRITERIA = ROOT / "config" / "gates.json"
DEFAULT_RESULTS = ROOT / "results"
ACCESS_LOG = "test_erisim_gunlugu.jsonl"

PASS = "GEÇTİ"
NO_EVIDENCE = "KANIT YOK"
WORSE = "KÖTÜLEŞTİ"
FAIL = "KALDI"
TOO_FEW = "YETERSİZ TEKRAR"
TOO_FEW_SAMPLES = "YETERSİZ ÖRNEK"
NO_DATA = "VERİ YOK"

KINDS = ("paired_gain", "paired_real_gain", "max_drop", "min_ratio")


class GateError(Exception):
    """Kurala aykırı ya da tutarsız bir puanlama veya karşılaştırma isteği."""


@dataclass
class GateResult:
    gate: str
    status: str
    detail: str
    numbers: dict = field(default_factory=dict)
    finding: bool = False  # True: başarı eşiği değil, araştırma bulgusu
    warnings: list[str] = field(default_factory=list)


def load_criteria(path: str | Path = DEFAULT_CRITERIA) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _read_json(path: Path) -> dict | None:
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@dataclass
class Run:
    path: Path
    meta: dict

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def condition(self) -> str:
        return self.meta["condition"]

    def report(self, test: str) -> dict | None:
        rep = _read_json(self.path / f"{test}.report.json")
        if rep is not None and "prompt_keys" not in rep:
            raise GateError(f"{self.path}/{test}.report.json: prompt_keys yok; raporu yeniden üret")
        return rep

    def extra(self, filename: str) -> dict | None:
        return _read_json(self.path / filename)


def load_run(path: str | Path) -> Run:
    path = Path(path)
    meta = _read_json(path / "meta.json")
    if meta is None or "condition" not in meta:
        raise GateError(f"{path}: meta.json yok ya da 'condition' alanı eksik")
    return Run(path, meta)


# --- Puanlama izni, veri özeti ve günlük ----------------------------------------


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_data(test: str, data_path: str | Path, criteria: dict) -> str:
    """Test verisinin özeti config'deki değerle aynı değilse durdurur; özeti döndürür."""
    digest = sha256_file(data_path)
    expected = criteria.get("data_sha256", {}).get(test)
    if not expected and test in criteria.get("final_only_tests", []):
        raise GateError(f"'{test}' son ölçüm testi ama veri özeti kayıtlı değil; önce özet config'e yazılmalı")
    if expected and digest != expected:
        raise GateError(
            f"{data_path}: veri özeti beklenenden farklı ({digest[:12]}..., beklenen {expected[:12]}...); "
            "test verisi değişmiş olabilir"
        )
    return digest


def guard_scoring(test: str, run_dir: str | Path | None, final: bool, criteria: dict) -> Run | None:
    """Son ölçüm testinde yalnızca A0 serbestçe puanlanır; diğer koşullar --final ve kilit ister."""
    run = load_run(run_dir) if run_dir else None
    if test in criteria["final_only_tests"] and run is not None and run.condition != "A0":
        if not final:
            raise GateError(
                f"'{test}' son ölçüm testi: {run.condition} koşusunun cevapları yalnızca --final ile puanlanır"
            )
        if not criteria.get("locked"):
            raise GateError(
                f"ölçütler kilitli değil ({criteria['version']}): {run.condition} koşusu son ölçüm testinde puanlanamaz"
            )
    return run


def log_event(results_root: str | Path, entry: dict) -> None:
    """Son ölçüm testine her dokunuşu (puanlama ya da karşılaştırma) ekleme yaparak kaydeder."""
    root = Path(results_root)
    root.mkdir(parents=True, exist_ok=True)
    record = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), **entry}
    with open(root / ACCESS_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


ENV_FIELDS = ("device", "dtype", "batch_size")


def generation_env(run: Run, test: str) -> dict:
    """Koşunun bu test için cevap üretim ortamı: test başına kayıt varsa o, yoksa koşunun genel kaydı."""
    source = run.meta.get("tests", {}).get(test) or run.meta
    return {key: source.get(key) for key in ENV_FIELDS}


def environment_warnings(test: str, base_runs: Sequence[Run], trained_runs: Sequence[Run], criteria: dict) -> list[str]:
    """Üretim ortamı uyarıları. Yalnızca uyarıdır; hiçbir eşiğin puanını ya da durumunu değiştirmez."""
    warnings = []
    envs = {run.name: generation_env(run, test) for run in [*base_runs, *trained_runs]}
    expected = criteria.get("generation_env")
    if expected:
        for name, env in envs.items():
            diff = [f"{k} {env.get(k)!r} (ölçüt {expected[k]!r})" for k in ENV_FIELDS if k in expected and env.get(k) != expected[k]]
            if diff:
                warnings.append(f"{name}: '{test}' cevapları ölçütteki ortamda üretilmemiş: {', '.join(diff)}")
    for key in ENV_FIELDS:
        if len({json.dumps(env.get(key)) for env in envs.values()}) > 1:
            warnings.append(f"'{test}': '{key}' koşular arasında farklı; tabanı aynı ortamda yeniden üret")
    return warnings


# --- Eşik türleri ---------------------------------------------------------------


def _flags(report: dict, exclude: set[str]) -> dict[str, float]:
    return {
        k: float(v)
        for k, v in zip(report["prompt_keys"], report["prompt_strict_flags"])
        if k not in exclude
    }


def _pool(reports: list[dict], exclude: set[str]) -> tuple[dict[str, float], list[dict[str, float]]]:
    """Tekrarları istek başına ortalar. Tüm koşular aynı istek kümesine sahip olmalı."""
    per_run = [_flags(r, exclude) for r in reports]
    keys = set(per_run[0])
    if any(set(f) != keys for f in per_run[1:]):
        raise GateError("koşuların istek kümeleri farklı; hepsi aynı test dosyasıyla puanlanmalı")
    pooled = {k: sum(f[k] for f in per_run) / len(per_run) for k in keys}
    return pooled, per_run


def paired_gain(name: str, cfg: dict, base: list[dict], trained: list[dict], criteria: dict) -> GateResult:
    finding = bool(cfg.get("finding"))
    if not base or not trained:
        return GateResult(name, NO_DATA, f"{cfg['test']} raporu eksik", finding=finding)
    exclude = set(criteria.get("exclude_keys", {}).get(cfg["test"], []))
    b, _ = _pool(base, exclude)
    t, per_run = _pool(trained, exclude)
    if set(b) != set(t):
        raise GateError("taban ve eğitilmiş koşuların istek kümeleri farklı")
    keys = sorted(t)
    mean, lo, hi = paired_bootstrap_diff(
        [t[k] for k in keys],
        [b[k] for k in keys],
        n_boot=criteria["n_boot"],
        alpha=criteria["alpha"],
        seed=criteria["bootstrap_seed"],
    )
    seed_diffs = [sum(run[k] - b[k] for k in keys) / len(keys) for run in per_run]

    if hi < 0:
        status = WORSE
    elif mean >= cfg["min_mean_diff"] and lo > 0 and all(d > 0 for d in seed_diffs):
        status = PASS
    else:
        status = NO_EVIDENCE
    if len(trained) < criteria["seeds_required"] and status != WORSE:
        status = TOO_FEW

    pct = round((1 - criteria["alpha"]) * 100)
    detail = (
        f"fark {mean:+.3f} (%{pct} aralık {lo:+.3f} / {hi:+.3f}); "
        f"tekrar başına fark: {', '.join(f'{d:+.3f}' for d in seed_diffs)}; "
        f"{len(keys)} istek, {len(trained)} tekrar"
    )
    numbers = {
        "n_prompts": len(keys),
        "excluded_keys": sorted(exclude),
        "base_mean": sum(b.values()) / len(b),
        "trained_mean": sum(t.values()) / len(t),
        "mean_diff": mean,
        "ci": [lo, hi],
        "seed_diffs": seed_diffs,
        "n_trained_runs": len(trained),
    }
    result = GateResult(name, status, detail, numbers, finding=finding)

    free = criteria.get("free_point_baselines", {}).get(cfg["test"])
    if free and not finding:
        margin = criteria.get("free_point_margin", 0.0)
        if numbers["trained_mean"] < free["echo"] + margin:
            result.warnings.append(
                f"eğitilmiş skor {numbers['trained_mean']:.3f}, isteği yansıtan sahte cevabın skoruna "
                f"({free['echo']:.3f}) {margin:.2f}'den yakın: cevaplara elle bak"
            )
    return result


def real_report(report: dict, diagnostics: dict | None) -> dict | None:
    """Raporun, görevi yapmayan cevapları "uymadı" sayan kopyası. Bu sayım yapılmamışsa None."""
    found = (diagnostics or {}).get("no_answer")
    if found is None or diagnostics["n"] != len(report["prompt_keys"]):
        return None
    fake = set(found["keys"])
    flags = [bool(f) and k not in fake for k, f in zip(report["prompt_keys"], report["prompt_strict_flags"])]
    return {**report, "prompt_strict_flags": flags}


def paired_real_gain(name: str, cfg: dict, base_runs: list[Run], trained_runs: list[Run], criteria: dict) -> GateResult:
    """``paired_gain`` ile aynı karar, ama yalnızca gerçek cevaplar geçmiş sayılır (ölçüt v2)."""

    def reports(runs: list[Run]) -> list[dict | None]:
        pairs = [(r.report(cfg["test"]), r.extra(f"{cfg['test']}.diagnostics.json")) for r in runs]
        return [real_report(rep, diag) if rep is not None else None for rep, diag in pairs]

    base, trained = reports(base_runs), reports(trained_runs)
    if any(r is None for r in base + trained):
        detail = f"{cfg['test']} raporu ya da gerçek cevap sayımı eksik (python -m harfiyen.diagnostics --run ... --test {cfg['test']})"
        return GateResult(name, NO_DATA, detail, finding=bool(cfg.get("finding")))
    # Sahte cevap tabanı uyarısı ham puana aittir; ham kazanç eşiği onu zaten verir.
    return paired_gain(name, cfg, base, trained, {**criteria, "free_point_baselines": {}})


def max_drop(name: str, cfg: dict, base_runs: list[Run], trained_runs: list[Run]) -> GateResult:
    def values(runs: list[Run]) -> list[float]:
        return [d[cfg["field"]] for d in (r.extra(cfg["file"]) for r in runs) if d is not None]

    b, t = values(base_runs), values(trained_runs)
    if not b or not t:
        return GateResult(name, NO_DATA, f"{cfg['file']} eksik")
    drop = sum(b) / len(b) - sum(t) / len(t)
    status = PASS if drop <= cfg["max_drop"] else WORSE
    result = GateResult(name, status, f"düşüş {drop:+.3f} (sınır {cfg['max_drop']:.3f})", {"drop": drop})
    # Taban ve eğitilmiş ölçüm aynı koşullarda yapılmadıysa fark ölçüm ortamından da gelebilir.
    files = [d for d in (r.extra(cfg["file"]) for r in base_runs + trained_runs) if d is not None]
    for key in cfg.get("same_fields", []):
        seen = {json.dumps(d.get(key), sort_keys=True) for d in files}
        if len(seen) > 1:
            result.warnings.append(f"{cfg['file']}: '{key}' koşular arasında farklı; tabanı aynı ortamda yeniden ölç")
    return result


def min_ratio(name: str, cfg: dict, base_runs: list[Run], trained_runs: list[Run]) -> GateResult:
    data = [d for d in (r.extra(cfg["file"]) for r in trained_runs) if d is not None]
    if not data:
        return GateResult(name, NO_DATA, f"{cfg['file']} eksik")
    num = sum(d[cfg["num"]] for d in data)
    den = sum(d[cfg["den"]] for d in data)
    min_den = cfg.get("min_den", 0)
    if den < min_den:
        return GateResult(name, TOO_FEW_SAMPLES, f"{den} örnek; en az {min_den} gerekli", {"den": den})
    ratio = num / den
    status = PASS if ratio >= cfg["min_ratio"] else FAIL
    return GateResult(
        name, status, f"oran {ratio:.3f} ({num}/{den}; sınır {cfg['min_ratio']:.2f})", {"ratio": ratio}
    )


# --- Karşılaştırma ----------------------------------------------------------------


def _applies(cfg: dict, base_runs: list[Run], trained_runs: list[Run]) -> bool:
    """Eşik, verilen koşu koşullarıyla (A0, B2, ...) ilgili mi?"""
    want_base = cfg.get("base_condition")
    want_trained = cfg.get("trained_condition", "*")
    if want_base and any(r.condition != want_base for r in base_runs):
        return False
    if want_trained != "*" and any(r.condition != want_trained for r in trained_runs):
        return False
    if want_trained == "*" and want_base and any(r.condition == want_base for r in trained_runs):
        return False
    return True


def compare(
    test: str,
    base_dirs: Sequence[str | Path],
    trained_dirs: Sequence[str | Path],
    *,
    final: bool = False,
    criteria: dict | None = None,
    results_root: str | Path = DEFAULT_RESULTS,
) -> list[GateResult]:
    criteria = criteria if criteria is not None else load_criteria()
    if test in criteria["final_only_tests"]:
        if not final:
            raise GateError(
                f"'{test}' son ölçüm testi: yalnızca --final ile karşılaştırılır. "
                "Ara kararlar için geliştirme setini (dev) kullan."
            )
        if not criteria.get("locked"):
            raise GateError(
                f"ölçütler kilitli değil ({criteria['version']}): son ölçüm testine bakmadan önce kilitlenmeli"
            )
    base_runs = [load_run(d) for d in base_dirs]
    trained_runs = [load_run(d) for d in trained_dirs]
    if not base_runs or not trained_runs:
        raise GateError("en az bir taban ve bir eğitilmiş koşu gerekli")
    base_reports = [r for r in (run.report(test) for run in base_runs) if r is not None]
    trained_reports = [r for r in (run.report(test) for run in trained_runs) if r is not None]

    results: list[GateResult] = []
    for name, cfg in criteria["gates"].items():
        kind = cfg["kind"]
        if kind not in KINDS:
            raise GateError(f"bilinmeyen eşik türü: {kind}")
        if not _applies(cfg, base_runs, trained_runs):
            continue
        if kind == "paired_gain":
            if cfg["test"] == test:
                results.append(paired_gain(name, cfg, base_reports, trained_reports, criteria))
        elif kind == "paired_real_gain":
            if cfg["test"] == test:
                results.append(paired_real_gain(name, cfg, base_runs, trained_runs, criteria))
        elif kind == "max_drop":
            results.append(max_drop(name, cfg, base_runs, trained_runs))
        else:
            results.append(min_ratio(name, cfg, base_runs, trained_runs))

    # Bozulma belirtileri (döngü, dil kayması, kesilme): eşik değil, elle bakma uyarısı.
    from .diagnostics import degradation_warnings

    gain = [r for r in results if not r.finding and criteria["gates"][r.gate]["kind"] == "paired_gain"]
    if gain:
        name = f"{test}.diagnostics.json"
        gain[0].warnings += degradation_warnings(
            base_runs[0].extra(name),
            [r.extra(name) for r in trained_runs],
            criteria.get("degradation_margin", 0.0),
        )
        gain[0].warnings += environment_warnings(test, base_runs, trained_runs, criteria)

    if test in criteria["final_only_tests"]:
        log_event(
            results_root,
            {
                "kind": "karşılaştırma",
                "test": test,
                "criteria_version": criteria["version"],
                "base": [r.name for r in base_runs],
                "trained": [r.name for r in trained_runs],
                "results": {r.gate: r.status for r in results},
            },
        )
    return results


# --- Durum ve çıktı ---------------------------------------------------------------


def status(criteria: dict, results_root: str | Path = DEFAULT_RESULTS) -> str:
    root = Path(results_root)
    lock = f"EVET ({criteria.get('locked_at')})" if criteria.get("locked") else "HAYIR"
    lines = [
        f"ölçütler: {criteria['version']} | kilit: {lock}",
        "eşikler: " + ", ".join(criteria["gates"]),
    ]
    metas = sorted(root.glob("*/meta.json")) if root.exists() else []
    if not metas:
        lines.append("koşu yok (results/<ad>/meta.json bulunamadı)")
    for meta_path in metas:
        run = load_run(meta_path.parent)
        files = sorted(p.name for p in run.path.iterdir() if p.name != "meta.json")
        lines.append(
            f"  {run.name}: koşul {run.condition}, model {run.meta.get('model')}, "
            f"tekrar {run.meta.get('seed')} | {', '.join(files) or 'dosya yok'}"
        )
    kinds: dict[str, int] = {}
    log = root / ACCESS_LOG
    if log.exists():
        with open(log, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    kind = json.loads(line).get("kind", "?")
                    kinds[kind] = kinds.get(kind, 0) + 1
    detail = f" ({', '.join(f'{k}: {v}' for k, v in sorted(kinds.items()))})" if kinds else ""
    lines.append(f"son ölçüm testlerine bakış sayısı: {sum(kinds.values())}{detail}")
    return "\n".join(lines)


def format_results(test: str, results: list[GateResult]) -> str:
    lines = [f"test: {test}"]
    for r in results:
        tag = " (bulgu)" if r.finding else ""
        lines.append(f"  [{r.status}] {r.gate}{tag}: {r.detail}")
        for w in r.warnings:
            lines.append(f"      UYARI: {w}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Harfiyen başarı eşikleri denetimi")
    p.add_argument("--criteria", default=str(DEFAULT_CRITERIA))
    p.add_argument("--results-root", default=str(DEFAULT_RESULTS))
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="ölçüt sürümü, kilit durumu ve koşular")
    c = sub.add_parser("compare", help="taban ile eğitilmiş koşuları eşiklere göre karşılaştır")
    c.add_argument("--test", required=True)
    c.add_argument("--base", nargs="+", required=True)
    c.add_argument("--trained", nargs="+", required=True)
    c.add_argument("--final", action="store_true", help="son ölçüm (yalnızca kilitli ölçütlerle)")
    c.add_argument("--json", action="store_true", help="sonucu JSON olarak yaz")
    args = p.parse_args(argv)

    criteria = load_criteria(args.criteria)
    if args.cmd == "status":
        print(status(criteria, args.results_root))
        return 0
    try:
        results = compare(
            args.test, args.base, args.trained,
            final=args.final, criteria=criteria, results_root=args.results_root,
        )
    except GateError as e:
        print(f"DURDURULDU: {e}")
        return 2
    if args.json:
        print(json.dumps([asdict(r) for r in results], ensure_ascii=False, indent=2))
    else:
        print(format_results(args.test, results))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
