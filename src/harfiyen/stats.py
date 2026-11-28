"""Güven aralıkları: 350 istekte tek bir sonucun hata payı yaklaşık ±5 puan olduğundan
farkları bootstrap aralıklarıyla değerlendiriyoruz."""

from __future__ import annotations

import random
from collections.abc import Sequence


def bootstrap_ci(
    values: Sequence[float | bool],
    *,
    n_boot: int = 10_000,
    alpha: float = 0.05,
    seed: int = 0,
) -> tuple[float, float]:
    """Ortalamanın (1 - alpha) bootstrap güven aralığı."""
    vals = [float(v) for v in values]
    n = len(vals)
    if n == 0:
        raise ValueError("boş liste için aralık hesaplanamaz")
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(vals, k=n)) / n for _ in range(n_boot))
    lo = means[int(alpha / 2 * n_boot)]
    hi = means[min(n_boot - 1, int((1 - alpha / 2) * n_boot))]
    return lo, hi


def paired_bootstrap_diff(
    a: Sequence[float | bool],
    b: Sequence[float | bool],
    *,
    n_boot: int = 10_000,
    alpha: float = 0.05,
    seed: int = 0,
) -> tuple[float, float, float]:
    """Aynı istekler üzerinde iki sistemin ortalama farkı (a - b): (fark, alt sınır, üst sınır)."""
    if len(a) != len(b):
        raise ValueError("eşleşik karşılaştırma için iki listenin uzunluğu eşit olmalı")
    diffs = [float(x) - float(y) for x, y in zip(a, b)]
    mean = sum(diffs) / len(diffs)
    lo, hi = bootstrap_ci(diffs, n_boot=n_boot, alpha=alpha, seed=seed)
    return mean, lo, hi
