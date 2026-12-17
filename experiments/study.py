from dataclasses import asdict
from datetime import datetime, timezone
from itertools import combinations
from statistics import mean, median
from time import perf_counter

import numpy as np

from ml.error_analysis import compare
from ml.evaluation import BITS, KS, average, contrast, measure
from ml.preprocessing import Config
from ml.search import BM25
from ml.statistics import holm, paired


def timing(times: list) -> dict:
    return dict(
        ms=mean(times),
        median=median(times),
        p95=float(np.percentile(times, 95)),
        p99=float(np.percentile(times, 99)) if len(times) >= 100 else None,
    )


def score(model, ds, qs, k: int, repeats: int = 1):
    rows = []
    times = []
    for q in qs:
        start = perf_counter()
        ranking = model.rank(q["text"])
        times.append((perf_counter() - start) * 1000)
        rows.append(measure(ranking, ds.labels[q["id"]], k))
    warm = []
    for _ in range(repeats):
        for q in qs:
            start = perf_counter()
            model.rank(q["text"])
            warm.append((perf_counter() - start) * 1000)
    return rows, dict(**model.stats, first_ms=mean(times), **timing(warm))


def study(ds, k=5, seed=42, stats=False, grid=False, benchmark=False, k1=1.5, b=0.75):
    start = perf_counter()
    qs = ds.select()
    if not qs:
        raise ValueError("Нет development")
    groups = [q["group"] for q in qs]
    docs = {i: v["text"] for i, v in ds.docs.items()}
    models = []
    rows = []
    per = []
    curves = {}
    for mask in range(16):
        model = BM25(docs, mask, k1, b)
        models.append(model)
        scores, t = score(model, ds, qs, k, 5 if benchmark else 1)
        per.append(scores)
        metrics = average(scores)
        diffs = [s["nDCG"] - base["nDCG"] for s, base in zip(scores, per[0])]
        baseline = mean(s["nDCG"] for s in per[0])
        rows.append(
            dict(
                mask=mask,
                **metrics,
                **t,
                delta=mean(diffs),
                percent=100 * mean(diffs) / baseline if baseline else None,
                win=sum(x > 1e-12 for x in diffs),
                loss=sum(x < -1e-12 for x in diffs),
                tie=sum(abs(x) <= 1e-12 for x in diffs),
            )
        )
        rankings = [model.rank(q["text"]) for q in qs]
        curves[str(mask)] = {
            str(j): average([measure(rank, ds.labels[q["id"]], j) for rank, q in zip(rankings, qs)])
            for j in KS
        }
    best = max(rows, key=lambda r: r["nDCG"])["mask"]
    effects = []
    interactions = []
    comparisons = []
    for m in metrics:
        family = []
        values = [[r[m] for r in pair] for pair in zip(*per)]
        for name, a in BITS.items():
            changes = [contrast(v, a) for v in values]
            base = mean(row[m] for row in rows if not row["mask"] & a)
            item = dict(metric=m, name=name, mean=mean(changes))
            if stats:
                item.update(paired(changes, groups, base, seed))
            effects.append(item)
            family.append(item)
        if stats:
            holm(family)
        for (x, a), (y, bit) in combinations(BITS.items(), 2):
            delta = [contrast(v, a, bit) for v in values]
            interactions.append(
                dict(
                    metric=m,
                    name=x + " × " + y,
                    **(paired(delta, groups, 0, seed) if stats else dict(mean=mean(delta))),
                )
            )
        if stats:
            holm(interactions[-6:])
    if stats:
        for mask in range(1, 16):
            comparisons.append(
                dict(
                    mask=mask,
                    **paired(
                        [r["nDCG"] - s["nDCG"] for r, s in zip(per[mask], per[0])],
                        groups,
                        rows[0]["nDCG"],
                        seed,
                    ),
                )
            )
        holm(comparisons)
    categories = {}
    for field in ("category", "query_type", "difficulty"):
        categories[field] = {
            value: [average([s for s, q in zip(p, qs) if q[field] == value]) for p in per]
            for value in sorted({q[field] for q in qs})
        }
    errors = sorted(
        [compare(models, q, ds.labels[q["id"]], k, 0, best) for q in qs],
        key=lambda e: e["delta"]["nDCG"],
    )
    gridrows = []
    if grid:
        if ds.name == "original":
            raise ValueError("Для сетки нужен development")
        for mask in range(16):
            for x in (0.5, 0.8, 1.0, 1.2, 1.5, 1.8, 2.0, 2.5):
                for y in (0, 0.25, 0.5, 0.75, 1.0):
                    model = models[mask]
                    vals = [
                        measure(model.rank_grid(q["text"], x, y), ds.labels[q["id"]], k) for q in qs
                    ]
                    gridrows.append(dict(mask=mask, k1=x, b=y, **average(vals)))
    algorithms = []
    algo_pairs = []
    for algo in ("Boolean", "TF-IDF", "BM25"):
        s, t = score(BM25(docs, 11, k1, b, algo), ds, qs, k, 3)
        if algo != "BM25" and stats:
            algo_pairs.append(
                dict(
                    algorithm=algo,
                    **paired(
                        [u["nDCG"] - v["nDCG"] for u, v in zip(s, per[11])],
                        groups,
                        rows[11]["nDCG"],
                        seed,
                    ),
                )
            )
        algorithms.append(dict(algorithm=algo, **average(s), **t))
    holm(algo_pairs)
    extras = []
    for opts in [
        dict(tokenizer="tech"),
        dict(tokenizer="hyphen"),
        dict(normalize_yo=True),
        dict(extended=True),
        dict(after=True),
        dict(stemming=True),
        dict(custom=("поиск", "для")),
    ]:
        mask = (
            9 if "stemming" in opts else 15 if set(opts) & {"after", "custom", "extended"} else 11
        )
        c = Config.from_mask(mask, **opts)
        s, t = score(BM25(docs, c, k1, b), ds, qs, k)
        extras.append(dict(config=asdict(c), baseline=mask, **average(s), **t))
    paths = [[0, 1, 3, 7, 15], [0, 8, 12, 14, 15], [15, 14, 13, 11, 7]]
    return dict(
        date=datetime.now(timezone.utc).isoformat(),
        dataset=ds.name,
        checksum=ds.checksum,
        split=qs[0]["split"],
        count=len(ds.docs),
        k=k,
        k1=k1,
        b=b,
        queries=qs,
        rows=rows,
        best=best,
        per=per,
        effects=effects,
        interactions=interactions,
        comparisons=comparisons,
        categories=categories,
        errors=errors,
        grid=gridrows,
        curves=curves,
        algorithms=algorithms,
        algorithm_tests=algo_pairs,
        extras=extras,
        paths=paths,
        seconds=perf_counter() - start,
    )


def freeze(report):
    def winner(entries):
        return {
            x: best[x]
            for best in [max(entries, key=lambda r: r["nDCG"])]
            for x in ("mask", "k1", "b")
        }

    fixed = dict(mask=report["best"], k1=report["k1"], b=report["b"])
    runs = {"base": dict(fixed, mask=0), "preprocessing": fixed}
    if report["grid"]:
        runs["tuning_11"] = winner([r for r in report["grid"] if r["mask"] == 11])
        runs["fixed_11"] = dict(fixed, mask=11)
        runs["joint"] = winner(report["grid"])
    return dict(checksum=report["checksum"], k=report["k"], runs=runs)


def heldout(ds, plan, seed):
    if ds.name == "original" or plan["checksum"] != ds.checksum:
        raise ValueError("Проверьте план")
    qs = ds.select("test")
    if not qs:
        raise ValueError("Нет тестовых запросов")
    results = {}
    for name, params in plan["runs"].items():
        model = BM25({i: v["text"] for i, v in ds.docs.items()}, **params)
        scores, t = score(model, ds, qs, plan["k"])
        results[name] = dict(**params, **average(scores), per=scores, **t)
    tests = []
    for a, b in [
        ("base", "preprocessing"),
        ("fixed_11", "tuning_11"),
        ("base", "joint"),
    ]:
        if b in results:
            tests.append(
                dict(
                    a=a,
                    b=b,
                    **paired(
                        [
                            s["nDCG"] - r["nDCG"]
                            for r, s in zip(results[a]["per"], results[b]["per"])
                        ],
                        [q["group"] for q in qs],
                        results[a]["nDCG"],
                        seed,
                    ),
                )
            )
    holm(tests)
    return dict(results=results, tests=tests, queries=qs)
