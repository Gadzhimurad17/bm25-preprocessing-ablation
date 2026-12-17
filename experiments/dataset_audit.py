"""Аудит оформления. Признаки не участвуют в ранжировании."""

import re
from collections import Counter, defaultdict
from itertools import combinations
from statistics import mean

from backend.repository import ROOT, dataset
from experiments.run import save
from ml.evaluation import average
from ml.preprocessing import tokenize


def overlap(a, b):
    return len(a & b) / (len(a | b) or 1)


def contains(hay, needle):
    return bool(needle) and any(
        hay[i : i + len(needle)] == needle for i in range(len(hay) - len(needle) + 1)
    )


def audit(ds):
    features = {}
    vocabulary = []
    templates = Counter()
    for i, d in ds.docs.items():
        title = d["title"]
        body = d["text"]
        raw = tokenize(body, 9)
        vocabulary.extend(raw)
        templates[
            re.sub(r"\w+", "W", body.replace(title, "§", 1)) if title else re.sub(r"\w+", "W", body)
        ] += 1
        features[i] = (
            raw,
            tokenize(body, 11),
            dict(
                length=len(raw),
                prefix=bool(title and body.startswith(title)),
                colon=bool(title and body.startswith(title + ":")),
                any_colon=":" in body,
            ),
        )
    groups = defaultdict(list)
    for q in ds.queries:
        a = tokenize(q["text"], 9)
        b = tokenize(q["text"], 11)
        for i, (raw, lem, other) in features.items():
            grade = ds.labels[q["id"]].get(i, 0)
            groups[grade].append(
                dict(
                    **other,
                    exact=contains(raw, a),
                    lemma=contains(lem, b),
                    all_terms=bool(a and set(a) <= set(raw)),
                    jaccard=overlap(set(a), set(raw)),
                    lemma_jaccard=overlap(set(b), set(lem)),
                )
            )
    docs = [d["text"] for d in ds.docs.values()]
    queries = [q["text"] for q in ds.queries]
    sets = [set(x[0]) for x in features.values()]
    return dict(
        documents=len(docs),
        queries=len(queries),
        titles=len({d["title"] for d in ds.docs.values()}),
        groups=len({q["group"] for q in ds.queries}),
        sizes=Counter(len(x[0]) for x in features.values()),
        query_lengths=Counter(len(tokenize(q, 9)) for q in queries),
        vocab=len(set(vocabulary)),
        ttr=len(set(vocabulary)) / len(vocabulary),
        short_proxy=mean(len(s) < 4 for s in sets),
        duplicate_documents=len(docs) - len(set(docs)),
        duplicate_queries=len(queries) - len(set(queries)),
        near_pairs=sum(overlap(a, b) >= 0.85 for a, b in combinations(sets, 2)),
        repeated_template_docs=sum(v for v in templates.values() if v > 1),
        format=average([x[2] for x in features.values()]),
        grades={g: dict(n=len(rows), **average(rows)) for g, rows in groups.items()},
    )


if __name__ == "__main__":
    for name in ["extended", "extended_v2"]:
        if (ROOT / "data" / name / "metadata.json").exists():
            save(ROOT / "results/audit" / f"{name}.json", audit(dataset(name)))
