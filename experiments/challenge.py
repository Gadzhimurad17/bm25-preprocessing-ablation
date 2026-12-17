import json

from backend.repository import ROOT
from ml.preprocessing import Config, tokens
from ml.search import BM25

from .run import save

if __name__ == "__main__":
    rows = json.loads((ROOT / "data/challenge/cases.json").read_text("utf8"))
    for row in rows:
        result = {}
        for label, c in [
            ("0", Config()),
            ("11", Config.from_mask(11)),
            ("15", Config.from_mask(15)),
            ("tech", Config.from_mask(11, tokenizer="tech", normalize_yo=True)),
        ]:
            q = row["query"]
            model = BM25(row["documents"], c)
            ranked = model.rank(q)
            terms = tokens(q, c)
            result[label] = dict(
                tokens=terms,
                ranked=ranked,
                rr=next((1 / i for i, (d, _) in enumerate(ranked, 1) if row["qrels"][d]), 0),
                common=sorted(set(terms) & set(tokens(row["documents"]["b"], c))),
            )
        row["results"] = result
    save(ROOT / "results/audit/challenge.json", rows)
