"""Конвертация локальной выборки в формат BM25 Lab без сетевого доступа."""

import argparse
import csv
import json
from pathlib import Path

from backend.repository import read_dataset


def convert(folder: Path, out: Path, source: str):
    out.mkdir(parents=True, exist_ok=False)

    def rows(name):
        with (folder / name).open(encoding="utf8") as f:
            yield from csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE)

    def write(file, row):
        file.write(json.dumps(row, ensure_ascii=False) + "\n")

    with (out / "documents.jsonl").open("w", encoding="utf8") as f:
        for i, title, text in rows("documents.tsv"):
            write(
                f,
                dict(
                    id=i,
                    title=title or i,
                    text=text,
                    source=source,
                    language="ru",
                    category="внешняя",
                ),
            )
    with (out / "queries.jsonl").open("w", encoding="utf8") as f:
        for split in ["development", "test"]:
            for i, text, group in rows(split + ".tsv"):
                write(
                    f,
                    dict(
                        id=i,
                        text=text,
                        group=group,
                        category="внешняя",
                        query_type="внешний",
                        difficulty="неизвестно",
                        split=split,
                    ),
                )
    with (out / "qrels.tsv").open("w", encoding="utf8") as f:
        f.write("query_id\tdocument_id\trelevance\n")
        for query, _, doc, grade in rows("qrels.tsv"):
            f.write(f"{query}\t{doc}\t{grade}\n")
    (out / "metadata.json").write_text(json.dumps(dict(source=source, demo=False)), encoding="utf8")
    read_dataset(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--source", required=True)
    a = parser.parse_args()
    convert(a.folder, a.out, a.source)
