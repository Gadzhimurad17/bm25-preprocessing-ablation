from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_data(folder=ROOT / 'data'):
    docs = dict(enumerate((folder / 'docs.txt').read_text('utf8').splitlines(), 1))
    queries = []
    for line in (folder / 'queries.tsv').read_text('utf8').splitlines():
        q, labels = line.split('\t')
        ids = set(map(int, labels.split()))
        if not ids or not ids <= docs.keys():
            raise ValueError(q)
        queries.append((q, ids))
    return docs, queries
