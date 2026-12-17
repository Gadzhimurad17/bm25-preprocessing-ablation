import csv
import hashlib
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_data(folder=ROOT / "data/original"):
    docs = dict(enumerate((folder / "docs.txt").read_text("utf8").splitlines(), 1))
    queries = []
    for line in (folder / "queries.tsv").read_text("utf8").splitlines():
        q, labels = line.split("\t")
        ids = set(map(int, labels.split()))
        if not ids or not ids <= docs.keys():
            raise ValueError(q)
        queries.append((q, ids))
    return docs, queries


@dataclass
class Dataset:
    name: str
    docs: dict
    queries: list
    labels: dict
    checksum: str
    meta: dict

    def select(self, split="development"):
        return [q for q in self.queries if self.name == "original" or q["split"] == split]


def read_rows(path: Path, fields: list) -> dict:
    rows = {}
    seen = set()
    for line in path.read_text("utf8").splitlines():
        row = json.loads(line)
        if not all(isinstance(row.get(k), str) and row[k].strip() for k in fields):
            raise ValueError(f"Пустое поле {path}")
        text = " ".join(row["text"].casefold().split())
        if row["id"] in rows or text in seen:
            raise ValueError("Дубликат " + text)
        seen.add(text)
        rows[row["id"]] = row
    if not rows:
        raise ValueError("Пустая коллекция")
    return rows


def read_dataset(folder: Path) -> Dataset:
    checksum = hashlib.sha256()
    for path in sorted(folder.glob("*")):
        if path.is_file():
            checksum.update(path.name.encode() + b"\0" + path.read_bytes())
    if folder.name == "original":
        docs, pairs = load_data(folder)
        queries = [
            dict(
                id=str(i),
                text=q,
                category="ИТ",
                difficulty="—",
                query_type="исходный",
                group=str(i),
                split="original",
            )
            for i, (q, _) in enumerate(pairs)
        ]
        return Dataset(
            "original",
            {i: dict(text=d, title="") for i, d in docs.items()},
            queries,
            {str(i): dict.fromkeys(ids, 1) for i, (_, ids) in enumerate(pairs)},
            checksum.hexdigest(),
            dict(synthetic=True),
        )
    docs = read_rows(
        folder / "documents.jsonl",
        ["id", "text", "title", "category", "source", "language"],
    )
    qs = read_rows(
        folder / "queries.jsonl",
        ["id", "text", "group", "category", "difficulty", "query_type", "split"],
    )
    groups = {}
    labels = {i: {} for i in qs}
    for q in qs.values():
        if (
            q["split"] not in ("development", "test")
            or groups.setdefault(q["group"], q["split"]) != q["split"]
        ):
            raise ValueError("Проверьте разбиение групп")
    with (folder / "qrels.tsv").open(encoding="utf8") as f:
        if next(f).strip() != "query_id\tdocument_id\trelevance":
            raise ValueError("Заголовок qrels")
        for q, i, v in csv.reader(f, delimiter="\t"):
            if q not in qs or i not in docs or i in labels[q] or v not in "0 1 2 3".split():
                raise ValueError("Ошибка qrels")
            labels[q][i] = int(v)
    if not all(any(r.values()) for r in labels.values()):
        raise ValueError("Нет релевантных документов")
    return Dataset(
        folder.name,
        docs,
        list(qs.values()),
        labels,
        checksum.hexdigest(),
        json.loads((folder / "metadata.json").read_text("utf8")),
    )


@lru_cache(8)
def _cached(name, signature):
    return read_dataset(ROOT / "data" / name)


def dataset(name: str) -> Dataset:
    if name not in ("original", "extended", "external", "extended_v2", "miracl_ru"):
        raise ValueError("Неизвестный корпус")
    folder = ROOT / "data" / name
    signature = tuple(
        (p.name, p.stat().st_mtime_ns, p.stat().st_size)
        for p in sorted(folder.iterdir())
        if p.is_file()
    )
    return _cached(name, signature)
