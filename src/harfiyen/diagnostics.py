"""Bozulma belirtileri: kurallara uysa bile bozuk olabilen cevapları sayar.

Kontrol kodu yalnızca kurala bakar; aynı cümleyi sonsuza dek tekrarlayan ya da başka dile kayan
bir cevap da kuralı geçebilir (Aşama 1 denetimi, docs/ilerleme.md). Buradaki sayılar bir eşik
değildir; eğitilmiş modelde tabana göre artarsa cevaplara elle bakılır. Puan hesaplamaz.

    loop            4'lü kelime gruplarının yarısından fazlası tekrar (en az 20 kelime)
    foreign_script  Latin dışı yazı (Çince, Kiril, Arap, ...) içeren cevap
    non_turkish     uzun ama neredeyse hiç Türkçeye özgü harf (ç ğ ı ö ş ü İ) içermeyen cevap
    truncated       uzunluk sınırında kesilen cevap (üretim kaydından)
    no_answer       görevi yapmayan cevap: çok kısa ya da konu dışı (``answer.problems``; istekler gerekir)

Ayrıca cevap uzunluğunun medyanı ve birbirinden farklı cevap sayısı yazılır. ``no_answer`` anahtarlarını
``paired_real_gain`` eşiği kullanır (gates.py).

Kullanım:
    python -m harfiyen.diagnostics --run results/<koşu>      -> <koşu>/<test>.diagnostics.json
"""

from __future__ import annotations

import argparse
import json
import unicodedata
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from statistics import median

from .answer import MIN_OWN_WORDS, problems
from .ifeval_tr import load_response_records, load_rows

KINDS = ("loop", "foreign_script", "non_turkish", "truncated")
LOOP_NGRAM = 4
LOOP_MIN_WORDS = 20
LOOP_THRESHOLD = 0.5
FOREIGN_PREFIXES = ("CJK", "HIRAGANA", "KATAKANA", "HANGUL", "CYRILLIC", "ARABIC", "HEBREW", "THAI", "DEVANAGARI", "GREEK")
TURKISH_ONLY = set("çğıöşüÇĞİÖŞÜ")
NON_TURKISH_MIN_LETTERS = 200
NON_TURKISH_MAX_SHARE = 0.005


def loop_ratio(text: str, n: int = LOOP_NGRAM) -> float:
    """Tekrar eden n'li kelime gruplarının oranı: 0 hiç tekrar yok, 1'e yakın hep aynı şey."""
    words = text.split()
    if len(words) < max(n, LOOP_MIN_WORDS):
        return 0.0
    grams = [tuple(words[i : i + n]) for i in range(len(words) - n + 1)]
    return 1 - len(set(grams)) / len(grams)


def is_loop(text: str) -> bool:
    return loop_ratio(text) > LOOP_THRESHOLD


def foreign_scripts(text: str) -> list[str]:
    """Cevapta geçen Latin dışı yazıların adları (sıralı)."""
    found = set()
    for ch in text:
        if ch.isalpha() and ord(ch) > 0x24F:
            name = unicodedata.name(ch, "")
            for prefix in FOREIGN_PREFIXES:
                if name.startswith(prefix):
                    found.add(prefix)
    return sorted(found)


def is_non_turkish(text: str) -> bool:
    letters = [ch for ch in text if ch.isalpha()]
    if len(letters) < NON_TURKISH_MIN_LETTERS:
        return False
    return sum(ch in TURKISH_ONLY for ch in letters) / len(letters) < NON_TURKISH_MAX_SHARE


def _truncated(record: dict) -> bool | None:
    if "truncated" in record:
        return bool(record["truncated"])
    if "finish_reason" in record:
        return record["finish_reason"] == "length"
    return None


def no_answer(records: Sequence[dict], rows: Sequence[Mapping] | None) -> dict | None:
    """Görevi yapmayan cevaplar. İstekler yoksa ya da bir cevabın isteği bulunamıyorsa None."""
    by_key = {str(r["key"]): r for r in rows or []}
    if not records or any(str(r["key"]) not in by_key for r in records):
        return None
    found = {str(r["key"]): problems(by_key[str(r["key"])], r["response"]) for r in records}
    keys = [k for k, hit in found.items() if hit]
    return {
        "n": len(keys),
        "rate": len(keys) / len(records),
        "keys": keys,
        "reasons": dict(sorted(Counter(x for hit in found.values() for x in hit).items())),
        "min_own_words": MIN_OWN_WORDS,
    }


def diagnose(records: Sequence[dict], rows: Sequence[Mapping] | None = None) -> dict:
    """Her belirti için sayı, oran ve anahtar listesi. Kesilme kaydı yoksa truncated None olur."""
    n = len(records)
    keys: dict[str, list[str]] = {
        "loop": [r["key"] for r in records if is_loop(r["response"])],
        "foreign_script": [r["key"] for r in records if foreign_scripts(r["response"])],
        "non_turkish": [r["key"] for r in records if is_non_turkish(r["response"])],
    }
    out: dict = {"n": n}
    for kind, ks in keys.items():
        out[kind] = {"n": len(ks), "rate": len(ks) / n if n else 0.0, "keys": ks}
    flags = [_truncated(r) for r in records]
    if n and all(f is not None for f in flags):
        ks = [r["key"] for r, f in zip(records, flags) if f]
        out["truncated"] = {"n": len(ks), "rate": len(ks) / n, "keys": ks, "source": "responses"}
    else:
        out["truncated"] = None
    out["no_answer"] = no_answer(records, rows)
    out["median_words"] = median(len(r["response"].split()) for r in records) if n else None
    out["distinct_responses"] = len({r["response"].strip() for r in records})
    return out


def degradation_warnings(base: dict | None, trained: Sequence[dict | None], margin: float) -> list[str]:
    """Eğitilmiş koşularda bir belirtinin oranı tabandan margin'den fazla yüksekse uyarı üretir."""
    if base is None or not trained or any(t is None for t in trained):
        return ["bozulma ölçümü eksik (python -m harfiyen.diagnostics --run ...): döngü ve dil kayması denetlenmedi"]
    warnings = []
    names = {"loop": "tekrar döngüsü", "foreign_script": "yabancı yazı", "non_turkish": "Türkçe olmayan cevap", "truncated": "kesilen cevap"}
    for kind in KINDS:
        if base.get(kind) is None or any(t.get(kind) is None for t in trained):
            warnings.append(f"{names[kind]} oranı karşılaştırılamadı: kayıt eksik")
            continue
        b = base[kind]["rate"]
        t = max(x[kind]["rate"] for x in trained)
        if t > b + margin:
            warnings.append(f"{names[kind]} oranı arttı: taban {b:.3f}, eğitilmiş (en yüksek) {t:.3f}: cevaplara elle bak")
    if base.get("no_answer") and all(t.get("no_answer") for t in trained):
        b, t = base["no_answer"]["rate"], max(x["no_answer"]["rate"] for x in trained)
        if t > b + margin:
            warnings.append(f"görevi yapmayan cevap oranı arttı: taban {b:.3f}, eğitilmiş (en yüksek) {t:.3f}: ödül kandırılmış olabilir")
    if base.get("median_words") and all(t.get("median_words") is not None for t in trained):
        b, t = base["median_words"], min(x["median_words"] for x in trained)
        if t < b / 2:
            warnings.append(f"cevaplar çok kısaldı: medyan kelime taban {b:g}, eğitilmiş (en düşük) {t:g}")
    return warnings


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Cevaplardaki bozulma belirtilerini sayar")
    p.add_argument("--run", required=True, help="koşu klasörü (içinde <test>.responses.jsonl)")
    p.add_argument("--test", default="ifeval_tr")
    p.add_argument("--data", default=None, help="istek dosyası (varsayılan: data/ifeval_tr.jsonl ya da datasets/<test>.jsonl)")
    p.add_argument("--final", action="store_true", help="son ölçüm: A0 dışındaki koşular için kilit ister")
    p.add_argument("--criteria", default=None)
    p.add_argument("--results-root", default=None)
    args = p.parse_args(argv)

    # Son ölçüm testinde eğitilmiş koşunun cevaplarına bakmak da bir erişimdir: kilit, --final ve günlük.
    from .gates import DEFAULT_CRITERIA, DEFAULT_RESULTS, ROOT, GateError, check_data, guard_scoring, load_criteria, log_event

    criteria = load_criteria(args.criteria or DEFAULT_CRITERIA)
    run = Path(args.run)
    if args.test in criteria.get("final_only_tests", []):
        try:
            guarded = guard_scoring(args.test, run, args.final, criteria)
        except GateError as e:
            print(f"DURDURULDU: {e}")
            return 2
        if guarded is not None and guarded.condition != "A0":
            log_event(
                args.results_root or DEFAULT_RESULTS,
                {"kind": "tanılama", "test": args.test, "criteria_version": criteria["version"], "run": guarded.name,
                 "condition": guarded.condition, "final": True},
            )
    data = Path(args.data) if args.data else ROOT / ("data" if args.test == "ifeval_tr" else "datasets") / f"{args.test}.jsonl"
    rows = None
    if data.exists():
        if criteria.get("data_sha256", {}).get(args.test):
            try:
                check_data(args.test, data, criteria)
            except GateError as e:
                print(f"DURDURULDU: {e}")
                return 2
        rows = load_rows(data)
    result = diagnose(load_response_records(run / f"{args.test}.responses.jsonl"), rows)
    if result["truncated"] is None:
        meta_path = run / "meta.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        count = meta.get("n_truncated", meta.get("truncated_this_session"))
        if count is not None and result["n"]:
            result["truncated"] = {"n": count, "rate": count / result["n"], "keys": None, "source": "meta"}
    out = run / f"{args.test}.diagnostics.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for kind in (*KINDS, "no_answer"):
        d = result[kind]
        print(f"{kind:<15} " + ("kayıt yok" if d is None else f"{d['n']:>3}/{result['n']}  ({d['rate']:.3f})"))
    print(f"medyan kelime   {result['median_words']}; farklı cevap {result['distinct_responses']}/{result['n']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
