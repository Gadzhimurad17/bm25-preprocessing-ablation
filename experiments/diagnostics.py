"""Development only. Контрольные вмешательства и анализ полноты."""

import json
import random
from collections import Counter, defaultdict
from dataclasses import replace
from statistics import mean

import numpy as np

from backend.repository import ROOT, dataset
from ml.evaluation import BITS, average, contrast
from ml.search import BM25, tokenize
from ml.statistics import holm, paired

from .dataset_audit import contains
from .run import save
from .study import study

OUT = ROOT / "results/audit"
DEPTHS = (1, 3, 5, 10, 20, 50)


def variant(ds, key):
    rewritten = json.loads((ROOT / "data/reword.json").read_text("utf8"))

    def edit(i, d):
        text = d["text"]
        title = d["title"]
        if not text.startswith(title + ":"):
            return text
        tail = text[len(title) + 2 :]
        if key == "B":
            return title + " " + tail
        if key == "C":
            return tail.rstrip(".") + " — " + title + "."
        if key == "D":
            return rewritten[i]
        raise ValueError(key)

    return replace(ds, docs={i: dict(d, text=edit(i, d)) for i, d in ds.docs.items()})


def bounds(ranks, k):
    if not ranks:
        raise ValueError("Нет релевантных документов")
    n = len(ranks)
    accessible = sum(p is not None for p in ranks)
    recall = sum(p is not None and p <= k for p in ranks) / n
    upper = min(k, accessible) / n
    return dict(recall=recall, coverage=accessible / n, upper=upper, gap=upper - recall)


def diagnose(ds, mask=11):
    qs = ds.select()
    texts = {i: d["text"] for i, d in ds.docs.items()}
    detail = []
    causes = Counter()
    observed = defaultdict(list)
    lengths = defaultdict(list)
    curves = defaultdict(list)
    for m in range(16):
        model = BM25(texts, m)
        counters = []
        for q in qs:
            qid = q["id"]
            query = q["text"]
            labels = {i: g for i, g in ds.labels[qid].items() if g > 0}
            ts = set(tokenize(query, m))
            rank = model.rank(query)
            positions = {i: j for j, (i, s) in enumerate(rank, 1)}
            matches = ts & model.df.keys()
            recovered = {}
            for name, bit in [("case", 1), ("punctuation", 8), ("forms", 2)]:
                alt = set(tokenize(query, m | bit))
                recovered[name] = mean(
                    i not in positions and bool(alt.intersection(tokenize(texts[i], m | bit)))
                    for i in labels
                )
            for name, remove in [
                ("end", lambda t: t.rstrip(".,!?;…")),
                ("colon", lambda t: t.replace(": ", " ", 1)),
            ]:
                recovered[name] = mean(
                    i not in positions and bool(ts.intersection(tokenize(remove(texts[i]), m)))
                    for i in labels
                )
            counters.append(
                dict(
                    empty=not rank,
                    miss=not any(i in labels for i, _ in rank[:5]),
                    oov=len(ts - matches) / (len(ts) or 1),
                    matched=len(matches),
                    **recovered,
                )
            )
            if m != mask:
                continue
            rows = []
            for i, g in labels.items():
                pos = positions.get(i)
                common = ts.intersection(tokenize(texts[i], m))
                raw = bool(set(query.split()).intersection(texts[i].split()))
                reason = (
                    ("потеря обработки" if raw else "нет совпадения")
                    if not common
                    else "ниже K"
                    if pos > 5
                    else "найден"
                )
                causes[reason] += 1
                rows.append(
                    dict(
                        id=i,
                        grade=g,
                        rank=pos,
                        common=len(common),
                        raw=raw,
                        exact=contains(tokenize(texts[i], 9), tokenize(query, 9)),
                        lemma=contains(tokenize(texts[i], 11), tokenize(query, 11)),
                        reason=reason,
                        nonrelevant_above=bool(
                            pos and pos > 5 and any(j not in labels for j, _ in rank[:5])
                        ),
                    )
                )
                lengths[min(50, len(texts[i].split()) // 5 * 5)].append(reason == "найден")
            found = sum(x["reason"] == "найден" for x in rows)
            detail.append(
                dict(id=qid, known=len(labels), found=found, missed=len(labels) - found, docs=rows)
            )
            for threshold in (1, 2, 3):
                ranks = [x["rank"] for x in rows if x["grade"] >= threshold]
                if ranks:
                    for k in DEPTHS:
                        curves[threshold, k].append(bounds(ranks, k))
        observed[m] = average(counters)
    return dict(
        mask=mask,
        baseline=observed,
        causes=causes,
        length={k: dict(n=len(v), hit=mean(v)) for k, v in sorted(lengths.items())},
        detail=detail,
        curves=[
            dict(threshold=t, k=k, n=len(v), **average(v)) for (t, k), v in sorted(curves.items())
        ],
    )


def stability(r):
    x = np.array([[z["nDCG"] for z in p] for p in r["per"]]).T
    groups = [q["group"] for q in r["queries"]]
    ids = sorted(set(groups))
    by = {g: [i for i, v in enumerate(groups) if v == g] for g in ids}
    records = []
    for seed in (17, 42, 101, 314, 2026):
        rng = random.Random(seed)
        seq = ids.copy()
        rng.shuffle(seq)
        folds = [("fold", [g for g in seq if g not in seq[j::5]]) for j in range(5)]
        folds += [("half", rng.sample(ids, len(ids) // 2)) for _ in range(5)]
        folds += [("bootstrap", rng.choices(ids, k=len(ids))) for _ in range(40)]
        for method, train in folds:
            valid = [g for g in ids if g not in train]
            if not valid:
                continue

            def indexes(keys):
                return [i for g in keys for i in by[g]]

            a = x[indexes(train)].mean(0)
            b = x[indexes(valid)].mean(0)
            order = np.argsort(-a, kind="stable")
            winner = int(order[0])
            diffs = [float((x[by[g], 11] - x[by[g], 15]).mean()) for g in valid]
            # Описательная доля интервалов, перекрывающих ноль.
            ci = np.quantile(
                np.random.default_rng(seed + len(records))
                .choice(diffs, (1000, len(valid)))
                .mean(1),
                [0.025, 0.975],
            )
            records.append(
                dict(
                    seed=seed,
                    method=method,
                    train=train,
                    valid=valid,
                    scores=a.tolist(),
                    validation=b.tolist(),
                    winner=winner,
                    margin=float(a[winner] - a[order[1]]),
                    tied=bool(ci[0] <= 0 <= ci[1]),
                )
            )

    def summary(rows):
        return dict(
            n=len(rows),
            margin=mean(z["margin"] for z in rows),
            overlap=mean(z["tied"] for z in rows),
            masks=[
                dict(
                    mask=m,
                    win=mean(z["winner"] == m for z in rows),
                    rank=mean(
                        1 + sum(a > z["scores"][m] + 1e-12 for a in z["scores"]) for z in rows
                    ),
                    sd=float(np.std([z["validation"][m] for z in rows])),
                )
                for m in range(16)
            ],
        )

    return dict(
        records=records,
        methods={
            kind: summary([z for z in records if z["method"] == kind])
            for kind in ["fold", "half", "bootstrap"]
        },
        pair=paired(x[:, 11] - x[:, 15], groups, float(x[:, 15].mean())),
    )


def factor_vectors(r):
    return {
        name: [contrast([s["nDCG"] for s in row], bit) for row in zip(*r["per"])]
        for name, bit in BITS.items()
    }


def main():
    base = dataset("extended")
    all_results = {}
    for key, name in [
        ("O", "original"),
        ("A", "extended"),
        ("B", "extended"),
        ("C", "extended"),
        ("D", "extended"),
        ("E", "extended_v2"),
        ("F", "miracl_ru"),
    ]:
        if not (ROOT / "data" / name).exists():
            continue
        print(key, flush=True)
        ds = variant(base, key) if key in "BCD" else dataset(name)
        r = study(ds, stats=True)
        vectors = factor_vectors(r)
        if key == "A":
            reference = vectors
        changes = []
        if key in "BCD":
            for n, v in vectors.items():
                changes.append(
                    dict(
                        name=n,
                        **paired(
                            np.subtract(v, reference[n]),
                            [q["group"] for q in ds.select()],
                            mean(reference[n]),
                        ),
                    )
                )
            holm(changes)

        def comparison(m):
            return paired(
                [b["nDCG"] - a["nDCG"] for a, b in zip(r["per"][m], r["per"][11])],
                [q["group"] for q in ds.select()],
                r["rows"][m]["nDCG"],
            )

        pairs = [dict(base=m, **comparison(m)) for m in (0, 9)]
        holm(pairs)
        bins = defaultdict(list)
        for q, s in zip(ds.select(), r["per"][11]):
            bins[len(q["text"].split())].append(s["nDCG"])
        all_results[key] = dict(
            name=name,
            n=len(r["queries"]),
            best=r["best"],
            changes=changes,
            pairs=pairs,
            query_lengths={k: mean(v) for k, v in sorted(bins.items())},
            **{
                k: r[k]
                for k in ["rows", "effects", "interactions", "algorithms", "algorithm_tests"]
            },
        )
        if key in "OAEF":
            diagnostic = diagnose(ds)
            save(OUT / (name + "-lexical.json"), diagnostic)
            all_results[key]["lexical"] = {k: v for k, v in diagnostic.items() if k != "detail"}
            s = stability(r)
            save(OUT / (name + "-resampling.json"), s)
            all_results[key]["stability"] = {k: v for k, v in s.items() if k != "records"}
        save(OUT / "research.json", all_results)


if __name__ == "__main__":
    main()
