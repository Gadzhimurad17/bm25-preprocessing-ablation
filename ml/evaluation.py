from math import log2
from statistics import mean


def metrics(ranking, relevant):
    hits = [r for r, (i, _) in enumerate(ranking[:5], 1) if i in relevant]
    ideal = sum(1 / log2(r + 1) for r in range(1, min(5, len(relevant)) + 1))
    return (sum(1 / log2(r + 1) for r in hits) / ideal,
            1 / hits[0] if hits else 0, len(hits) / len(relevant))


def evaluate(models, queries):
    rows = []
    for mask, model in enumerate(models):
        scores = [metrics(model.rank(q), ids) for q, ids in queries]
        rows.append([mask, *map(mean, zip(*scores))])
    return rows
