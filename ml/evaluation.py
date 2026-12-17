from math import log2
from statistics import mean

KS = (1, 3, 5, 10, 20)
BITS = {"Регистр": 1, "Леммы": 2, "Стоп-слова": 4, "Токенизация": 8}


def measure(ranking: list, labels: dict, k: int = 5) -> dict[str, float]:
    """Gain 2^r-1, бинарный порог 1. Недостающие позиции дают ноль."""
    if k <= 0:
        raise ValueError("K > 0")
    grades = [labels.get(i, 0) for i, _ in ranking[:k]]
    ideal = sorted(labels.values(), reverse=True)[:k]

    def dcg(values):
        return sum((2**g - 1) / log2(j + 2) for j, g in enumerate(values))

    hits = [j for j, g in enumerate(grades, 1) if g > 0]
    n = sum(g > 0 for g in labels.values())
    p = len(hits) / k
    r = len(hits) / (n or 1)
    return dict(
        nDCG=dcg(grades) / (dcg(ideal) or 1),
        MRR=1 / hits[0] if hits else 0.0,
        Recall=r,
        Precision=p,
        F1=2 * p * r / (p + r or 1),
        HitRate=float(bool(hits)),
        MAP=sum(j / h for j, h in enumerate(hits, 1)) / (min(k, n) or 1),
    )


def metrics(ranking: list, relevant: set) -> tuple:
    m = measure(ranking, dict.fromkeys(relevant, 1))
    return m["nDCG"], m["MRR"], m["Recall"]


def evaluate(models, queries):
    return [
        [mask, *map(mean, zip(*(metrics(model.rank(q), ids) for q, ids in queries)))]
        for mask, model in enumerate(models)
    ]


def average(rows: list[dict]) -> dict:
    return {m: mean(r[m] for r in rows) for m in rows[0]}


def contrast(values: list, a: int, b: int = 0) -> float:
    """Усреднение по фоновым маскам без масштабирования."""
    return mean(
        values[i + a] - values[i]
        if not b
        else values[i + a + b] - values[i + a] - values[i + b] + values[i]
        for i in range(16)
        if not i & (a | b)
    )
