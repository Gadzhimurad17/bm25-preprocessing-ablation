from functools import lru_cache
from time import perf_counter

from ml.evaluation import evaluate, measure
from ml.preprocessing import MORPH, Config, trace
from ml.search import BM25

from .repository import dataset, load_data
from .schemas import Params


@lru_cache(6)
def index(name, checksum, c, k1, b, algo):
    return BM25({i: v["text"] for i, v in dataset(name).docs.items()}, c, k1, b, algo)


def prepare(p: Params):
    c = Config.from_mask(
        p.mask,
        tokenizer=p.tokenizer,
        normalize_yo=p.normalize_yo,
        stemming=p.stemming,
        after=p.after,
        extended=p.extended,
        custom=tuple(p.custom.split()),
    )
    return c, trace(p.q, c)


def preprocess(p: Params):
    _, steps = prepare(p)
    return dict(
        steps=steps,
        alternatives={
            w: [
                dict(word=a.normal_form, tag=str(a.tag), score=a.score)
                for a in MORPH.parse(w)
            ]
            for w in steps["токенизация"]
        },
    )


def search(p: Params):
    ds = dataset(p.dataset)
    c, steps = prepare(p)
    model = index(ds.name, ds.checksum, c, p.k1, p.b, p.algorithm)
    start = perf_counter()
    ranking = model.rank(p.q)
    elapsed = 1000 * (perf_counter() - start)
    labels = next((ds.labels[q["id"]] for q in ds.queries if q["text"] == p.q), None)
    results = []
    for i, s in ranking[: p.k]:
        d = ds.docs[i]
        t = trace(d["text"], c)
        spans = [
            span
            for token, span in zip(t["tokens"], t["spans"])
            if token in steps["tokens"]
        ]
        results.append(
            dict(
                id=i,
                score=s,
                **d,
                spans=spans,
                explain=model.explain(p.q, i),
                grade=labels.get(i, 0) if labels is not None else None,
            )
        )
    return dict(
        tokens=steps["tokens"],
        steps=steps,
        ms=elapsed,
        results=results,
        hits=[(r["id"], r["text"], r["score"]) for r in results],
        metrics=measure(ranking, labels, p.k) if labels is not None else None,
    )


class SearchService:
    @property
    @lru_cache(1)
    def report(self):
        docs, qs = load_data()
        return dict(
            rows=evaluate([BM25(docs, m) for m in range(16)], qs),
            queries=[q for q, _ in qs],
            count=len(docs),
        )

    def search(self, q, mask):
        return search(Params(q=q, mask=mask))
