"""GRPO'nun torch gerektirmeyen parçaları: avantaj hesabı, istek sırası, adım özeti.

GRPO (Group Relative Policy Optimization) kısaca: model aynı isteğe bir grup cevap yazar (burada 8),
her cevap ödül alır, ödülü grubun ortalamasından yüksek olan cevapların olasılığı artırılır, düşük
olanlarınki azaltılır. Ayrı bir "değer modeli" gerekmez; karşılaştırma grubun kendi içinde yapılır.
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Mapping, Sequence

ADV_EPS = 1e-4


def advantages(rewards: Sequence[float], eps: float = ADV_EPS) -> list[float]:
    """Grup içi avantaj: (ödül - ortalama) / standart sapma.

    Bütün ödüller aynıysa (hepsi başarılı ya da hepsi başarısız) grup bir şey öğretmez: avantajlar 0 olur.
    """
    n = len(rewards)
    if n == 0:
        return []
    mean = sum(rewards) / n
    std = (sum((r - mean) ** 2 for r in rewards) / n) ** 0.5
    if std < eps:
        return [0.0] * n
    return [(r - mean) / std for r in rewards]


def prompt_schedule(n_rows: int, n_steps: int, prompts_per_step: int, seed: int) -> list[list[int]]:
    """Her adımda hangi isteklerin kullanılacağı. Tohuma bağlıdır; kaldığı yerden devam için yeniden üretilebilir.

    İstekler karıştırılıp sırayla tüketilir; liste biterse yeniden karıştırılır. Böylece her istek
    yaklaşık eşit sayıda kullanılır.
    """
    rng = random.Random(seed)
    need = n_steps * prompts_per_step
    order: list[int] = []
    while len(order) < need:
        batch = list(range(n_rows))
        rng.shuffle(batch)
        order.extend(batch)
    return [order[i * prompts_per_step : (i + 1) * prompts_per_step] for i in range(n_steps)]


def step_summary(
    rewards: Sequence[Sequence[float]],
    guard_hits: Sequence[Sequence[str]],
    lengths: Sequence[int],
    truncated: Sequence[bool],
) -> dict:
    """Bir eğitim adımının günlük satırı: ödül, tam puan oranı, öğretici grup oranı, bozulma belirtileri."""
    flat = [r for group in rewards for r in group]
    n = len(flat)
    informative = sum(1 for group in rewards if max(group) - min(group) > ADV_EPS)
    guards = Counter(name for hits in guard_hits for name in hits)
    return {
        "n_samples": n,
        "reward_mean": round(sum(flat) / n, 4) if n else 0.0,
        "reward_full": round(sum(1 for r in flat if r == 1.0) / n, 4) if n else 0.0,
        "informative_groups": round(informative / len(rewards), 4) if rewards else 0.0,
        "truncated": round(sum(bool(t) for t in truncated) / n, 4) if n else 0.0,
        "mean_tokens": round(sum(lengths) / n, 1) if n else 0.0,
        "guards": dict(sorted(guards.items())),
    }


def moving_mean(values: Sequence[float], window: int) -> list[float]:
    """Kayan ortalama (ödül eğrisini okumak için)."""
    out, total = [], 0.0
    for i, v in enumerate(values):
        total += v
        if i >= window:
            total -= values[i - window]
        out.append(total / min(i + 1, window))
    return out


def reward_trend(log: Sequence[Mapping], window: int = 20) -> dict:
    """Günlüğün başındaki ve sonundaki ortalama ödül: "ödül artıyor mu?" sorusu için."""
    values = [float(row["reward_mean"]) for row in log if "reward_mean" in row]
    if len(values) < 2 * window:
        return {"n_steps": len(values), "enough": False}
    first, last = sum(values[:window]) / window, sum(values[-window:]) / window
    return {"n_steps": len(values), "enough": True, "first": round(first, 4), "last": round(last, 4), "gain": round(last - first, 4)}


def load_log(path) -> list[dict]:
    import json

    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def pilot_report(log: Sequence[Mapping], window: int = 20) -> dict:
    """Pilotun çıkış koşulu için özet: ödül artıyor mu, cevaplar düzgün bitiyor mu?"""
    rows = [r for r in log if "reward_mean" in r and r.get("phase") != "sft"]
    if not rows:
        return {"n_steps": 0}
    head, tail = rows[:window], rows[-window:]
    mean = lambda part, key: round(sum(float(r[key]) for r in part) / len(part), 4)  # noqa: E731
    guards = lambda part: dict(sorted(Counter(k for r in part for k, v in r.get("guards", {}).items() for _ in range(v)).items()))  # noqa: E731
    return {
        "n_steps": len(rows),
        "window": min(window, len(rows)),
        "reward_mean": {"first": mean(head, "reward_mean"), "last": mean(tail, "reward_mean")},
        "reward_full": {"first": mean(head, "reward_full"), "last": mean(tail, "reward_full")},
        "truncated": {"first": mean(head, "truncated"), "last": mean(tail, "truncated")},
        "mean_tokens": {"first": mean(head, "mean_tokens"), "last": mean(tail, "mean_tokens")},
        "informative_groups": {"first": mean(head, "informative_groups"), "last": mean(tail, "informative_groups")},
        "guards": {"first": guards(head), "last": guards(tail)},
        "trend": reward_trend(rows, window),
    }


def main(argv: Sequence[str] | None = None) -> int:
    import argparse
    import json
    from pathlib import Path

    p = argparse.ArgumentParser(description="Eğitim günlüğünün özeti (ilk ve son adımlar)")
    p.add_argument("run", help="koşu klasörü (içinde train_log.jsonl)")
    p.add_argument("--window", type=int, default=20)
    args = p.parse_args(argv)
    report = pilot_report(load_log(Path(args.run) / "train_log.jsonl"), args.window)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
