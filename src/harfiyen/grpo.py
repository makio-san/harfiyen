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
