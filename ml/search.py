from collections import Counter, defaultdict
from math import isfinite, log1p, sqrt
from time import perf_counter

from .preprocessing import Config, tokens
from .preprocessing import tokenize as tokenize


class BM25:
    def __init__(
        self,
        docs: dict,
        mask: int | Config,
        k1: float = 1.5,
        b: float = 0.75,
        algorithm: str = "BM25",
    ):
        if (
            not docs
            or not isfinite(k1)
            or k1 <= 0
            or not 0 <= b <= 1
            or algorithm not in ("BM25", "Boolean", "TF-IDF")
        ):
            raise ValueError("Проверьте корпус и параметры модели")
        self.config = mask if isinstance(mask, Config) else Config.from_mask(mask)
        self.k1, self.b, self.algorithm = k1, b, algorithm
        self.build_index(docs)

    def build_index(self, docs: dict):
        start = perf_counter()
        counts = {i: Counter(tokens(d, self.config)) for i, d in docs.items()}
        prepared = perf_counter()
        self.lengths = {i: c.total() for i, c in counts.items()}
        self.avg = sum(self.lengths.values()) / len(counts)
        self.df = Counter(t for c in counts.values() for t in c)
        self.n = len(counts)
        self.index = defaultdict(dict)
        self.norm = {}
        for i, c in counts.items():
            self.norm[i] = self.k1 * (1 - self.b + self.b * self.lengths[i] / (self.avg or 1))
            cosine = (
                sqrt(sum((f * self.idf(t)) ** 2 for t, f in c.items()))
                if self.algorithm == "TF-IDF"
                else 1
            )
            for t, f in c.items():
                weight = self.idf(t) * f * (self.k1 + 1) / (f + self.norm[i])
                if self.algorithm == "Boolean":
                    weight = 1
                if self.algorithm == "TF-IDF":
                    weight = f * self.idf(t) / cosine
                self.index[t][i] = (f, weight)
        self.stats = dict(
            preprocess_ms=(prepared - start) * 1000,
            index_ms=(perf_counter() - prepared) * 1000,
            vocab=len(self.df),
            postings=self.df.total(),
        )

    def idf(self, t: str) -> float:
        if self.algorithm == "TF-IDF":
            return 1 + log1p((self.n - self.df[t]) / (1 + self.df[t]))
        return log1p((self.n - self.df[t] + 0.5) / (self.df[t] + 0.5))

    def query(self, q: str) -> dict:
        counts = Counter(tokens(q, self.config))
        if self.algorithm != "TF-IDF":
            return dict.fromkeys(counts, 1)
        weights = {t: f * self.idf(t) for t, f in counts.items() if t in self.df}
        norm = sqrt(sum(v * v for v in weights.values()))
        return {t: v / norm for t, v in weights.items()}

    def rank_grid(self, query: str, k1: float, b: float) -> list:
        """Повторно используем postings. Только BM25, веса считаются для кандидатов."""
        if self.algorithm != "BM25" or not 0 <= b <= 1 or k1 <= 0 or not isfinite(k1):
            raise ValueError("Параметры сетки")
        scores = Counter()
        for t in self.query(query):
            idf = self.idf(t)
            for i, (f, _) in self.index.get(t, {}).items():
                norm = k1 * (1 - b + b * self.lengths[i] / self.avg)
                scores[i] += idf * f * (k1 + 1) / (f + norm)
        return sorted(scores.items(), key=lambda item: (-item[1], item[0]))

    def rank(self, query: str) -> list:
        scores = Counter()
        for t, x in self.query(query).items():
            for i, (_, weight) in self.index.get(t, {}).items():
                scores[i] += weight * x
        if self.algorithm == "Boolean":
            scores = {i: 1 for i in scores}
        return sorted(scores.items(), key=lambda p: (-p[1], p[0]))

    def explain(self, q: str, i) -> dict:
        terms = []
        for t, x in self.query(q).items():
            if i in self.index.get(t, {}):
                tf, w = self.index[t][i]
                terms.append(dict(term=t, tf=tf, df=self.df[t], idf=self.idf(t), value=w * x))
        if self.algorithm == "Boolean":
            for term in terms:
                term["value"] = 1 / len(terms)
        return dict(
            length=self.lengths[i],
            avg=self.avg,
            norm=self.norm[i],
            terms=terms,
            score=sum(t["value"] for t in terms),
        )

    def get_statistics(self) -> dict:
        return self.stats.copy()
