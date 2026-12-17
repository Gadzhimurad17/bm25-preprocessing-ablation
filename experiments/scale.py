"""Локальный микробенчмарк. Строки для нагрузки не участвуют в оценке."""

import json
import subprocess
import sys
from time import perf_counter

from backend.repository import ROOT, dataset
from ml.preprocessing import lemma, tokens
from ml.search import BM25

from .run import save
from .study import timing


def measure_size(n):
    s = perf_counter()
    ds = dataset("original" if n == 24 else "extended" if n == 300 else "extended_v2")
    texts = [d["text"] for d in ds.docs.values()]
    docs = {i: texts[i % len(texts)] + (f" {i}" if n > 500 else "") for i in range(n)}
    load = perf_counter() - s

    def build():
        start = perf_counter()
        indexes = [BM25(docs, j) for j in range(16)]
        return indexes, 1000 * (perf_counter() - start)

    tokens.cache_clear()
    lemma.cache_clear()
    start = perf_counter()
    model = BM25(docs, 11)
    one = 1000 * (perf_counter() - start)

    def latency():
        t = perf_counter()
        model.rank("поиск в массиве")
        return 1000 * (perf_counter() - t)

    first = latency()
    times = timing([latency() for _ in range(500)])
    tokens.cache_clear()
    lemma.cache_clear()
    models, elapsed = build()
    warm = timing([latency() for _ in range(500)])
    try:
        import resource

        rss = resource.getrusage(0).ru_maxrss
    except ImportError:
        rss = None
    return dict(
        n=n,
        load_ms=1000 * load,
        one_ms=one,
        all_ms=elapsed,
        first_ms=first,
        repeat=times,
        after_full_build=warm,
        rss=rss,
        cache=tokens.cache_info()._asdict(),
    )


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(json.dumps(measure_size(int(sys.argv[1]))))
    else:
        rows = [
            json.loads(subprocess.check_output([sys.executable, "-m", "experiments.scale", str(n)]))
            for n in [24, 300, 500, 1000, 5000]
        ]
        save(ROOT / "results/audit/scale.json", rows)
