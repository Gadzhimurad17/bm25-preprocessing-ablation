"""Выборка MIRACL RU dev. Запускается только явно."""

import argparse
import csv
import gzip
import hashlib
import json
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = "https://huggingface.co/datasets/miracl/"
ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(url, path, expected=None):
    if path.exists() and (not expected or digest(path) == expected):
        return
    tmp = path.with_suffix(path.suffix + ".part")
    subprocess.run(
        ["curl", "--retry", "3", "--max-time", "240", "-fsSL", url, "-o", str(tmp)], check=True
    )
    if expected and digest(tmp) != expected:
        raise ValueError("SHA256 " + path.name)
    tmp.replace(path)


def prepare(cache, out, n, seed, workers):
    cache.mkdir(parents=True, exist_ok=True)
    for part in ["qrels", "topics"]:
        fetch(
            BASE + f"miracl/resolve/main/miracl-v1.0-ru/{part}/{part}.miracl-v1.0-ru-dev.tsv",
            cache / part,
        )
    fetch(
        "https://huggingface.co/api/datasets/miracl/miracl-corpus/tree/main/miracl-corpus-v1.0-ru",
        cache / "manifest",
    )
    files = json.loads((cache / "manifest").read_text())
    if len(files) != 20:
        raise ValueError("Изменился состав MIRACL")

    def shard(info):
        path = cache / Path(info["path"]).name
        fetch(BASE + "miracl-corpus/resolve/main/" + info["path"], path, info["lfs"]["oid"])
        print("SHA256 OK", path.name, flush=True)
        return path

    with ThreadPoolExecutor(workers) as pool:
        paths = list(pool.map(shard, files))
    rng = random.Random(seed)
    topics = dict(line.split("\t", 1) for line in (cache / "topics").read_text("utf8").splitlines())
    labels = {q: {} for q in topics}
    for q, _, i, v in csv.reader((cache / "qrels").read_text().splitlines(), delimiter="\t"):
        labels[q][i] = int(v)
    qs = rng.sample(sorted(q for q in labels if any(labels[q].values())), n)
    wanted = {i for q in qs for i in labels[q]}
    articles = {i.split("#")[0] for i in wanted}
    docs = {}
    neighbors = {}
    random_pool = []
    seen = 0
    for path in sorted(paths):
        print("Поток", path, flush=True)
        with gzip.open(path, "rb") as f:
            for line in f:
                i = line.split(b'"', 4)[3].decode()
                if i in wanted:
                    docs[i] = json.loads(line)
                elif i.partition("#")[0] in articles:
                    neighbors.setdefault(i.partition("#")[0], line)
                else:
                    seen += 1
                    if len(random_pool) < n:
                        random_pool.append(line)
                    else:
                        pos = rng.randrange(seen)
                        if pos < n:
                            random_pool[pos] = line
    if missing := wanted - docs.keys():
        raise ValueError(f"Нет {len(missing)} оценённых документов")
    for line in random_pool + rng.sample(list(neighbors.values()), min(n, len(neighbors))):
        d = json.loads(line)
        docs[d["docid"]] = d
    out.mkdir(parents=True, exist_ok=True)

    def write(name, rows):
        (out / name).write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
            encoding="utf8",
            newline="\n",
        )

    write(
        "documents.jsonl",
        [
            dict(
                id=i,
                title=d["title"] or i,
                text=d["text"],
                category="Wikipedia",
                language="ru",
                source="MIRACL RU",
            )
            for i, d in sorted(docs.items())
        ],
    )
    write(
        "queries.jsonl",
        [
            dict(
                id=q,
                text=topics[q],
                category="Wikipedia",
                group=q,
                split="development",
                query_type="MIRACL",
                difficulty="unknown",
            )
            for q in qs
        ],
    )
    (out / "qrels.tsv").write_text(
        "query_id\tdocument_id\trelevance\n"
        + "".join(f"{q}\t{i}\t{v}\n" for q in qs for i, v in labels[q].items()),
        encoding="utf8",
        newline="\n",
    )
    write(
        "metadata.json",
        [
            dict(
                source="MIRACL RU dev",
                version="1.0",
                seed=seed,
                synthetic=False,
                judged_pool=len(wanted),
                n=n,
                source_hashes={f: digest(cache / f) for f in ["topics", "qrels", "manifest"]},
            )
        ],
    )
    sys.path.insert(0, str(ROOT))
    from backend.repository import read_dataset

    print(len(read_dataset(out).docs), "документов")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--language", choices=["ru"], default="ru")
    p.add_argument("--cache", type=Path, default=ROOT / ".miracl")
    p.add_argument("--out", type=Path, default=ROOT / "data/miracl_ru")
    p.add_argument("--queries", type=int, default=80)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--workers", type=int, default=3)
    args = p.parse_args()
    prepare(args.cache, args.out, args.queries, args.seed, args.workers)
