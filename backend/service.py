from ml.search import BM25, tokenize
from ml.evaluation import evaluate
from .repository import load_data


class SearchService:
    def __init__(self):
        self.docs, queries = load_data()
        self.models = [BM25(self.docs, m) for m in range(16)]
        self.report = dict(rows=evaluate(self.models, queries), count=len(self.docs),
                           queries=[q for q, _ in queries])

    def search(self, q, mask):
        if not 0 <= mask < 16 or not 0 < len(q.strip()) <= 300:
            raise ValueError
        results = self.models[mask].rank(q)[:5]
        return dict(tokens=tokenize(q, mask),
                    hits=[(i, self.docs[i], score) for i, score in results])
