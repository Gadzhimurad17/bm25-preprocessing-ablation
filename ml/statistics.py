import numpy as np


def exact_sign(sums):
    """Перебираем все 2^G вариантов целых групп."""
    if not 0 < len(sums) <= 16:
        raise ValueError("Для точного теста нужны 1–16 групп")
    dist = np.array([0.0])
    for v in sums:
        dist = np.concatenate([dist + v, dist - v])
    return float(np.mean(abs(dist) >= abs(sum(sums)) - 1e-12))


def paired(delta: list, groups: list, base: float, seed: int = 42, reps: int = 10000) -> dict:
    """Парный кластерный bootstrap и рандомизация знака всей группы."""
    x = np.array(delta, float)
    g, idx = np.unique(groups, return_inverse=True)
    n = len(g)
    if len(x) != len(groups) or not n or not np.isfinite(x).all() or reps < 2:
        raise ValueError("Нет согласованных пар")
    sums = np.bincount(idx, weights=x)
    sizes = np.bincount(idx)
    rng = np.random.default_rng(seed)
    boot = []
    extreme = 0
    for start in range(0, reps, 500):
        shape = (min(reps - start, 500), n)
        draw = rng.integers(n, size=shape)
        boot.extend(sums[draw].sum(1) / sizes[draw].sum(1))
        perm = ((2 * rng.integers(2, size=shape) - 1) * sums).sum(1)
        extreme += int((abs(perm) >= abs(x.sum()) - 1e-12).sum())
    mc = (1 + extreme) / (1 + reps)
    return dict(
        method="exact" if n <= 16 else "Monte Carlo",
        p_mc=mc,
        mean=float(x.mean()),
        median=float(np.median(x)),
        sd=float(x.std(ddof=1)) if len(x) > 1 else None,
        se=float(np.std(boot, ddof=1)),
        ci=np.quantile(boot, [0.025, 0.975]).tolist(),
        p=exact_sign(sums) if n <= 16 else mc,
        n=len(x),
        groups=n,
        percent=float(100 * x.mean() / base) if base else None,
    )


def holm(rows: list):
    running = 0
    for j, row in enumerate(sorted(rows, key=lambda r: r["p"])):
        running = max(running, min(1, row["p"] * (len(rows) - j)))
        row["holm"] = running
