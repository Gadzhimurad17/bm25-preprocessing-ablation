"""Слепая разметка локально. Файлы судей не входят в поставку."""

import argparse
import csv
import json
import random
from pathlib import Path

import numpy as np

from backend.repository import dataset


def agreement(a, b):
    keys = sorted(a.keys() & b.keys())
    if not keys:
        raise ValueError("Нет общих оценок")
    counts = np.zeros((4, 4), int)
    for k in keys:
        counts[a[k], b[k]] += 1
    expected = np.outer(counts.sum(1), counts.sum(0)) / len(keys)

    def kappa(weights):
        den = (expected * weights).sum()
        return float(1 - (counts * weights).sum() / den) if den else None

    return dict(
        n=len(keys),
        agreement_percent=float(100 * counts.trace() / len(keys)),
        matrix=counts.tolist(),
        kappa=kappa(1 - np.eye(4)),
        linear=kappa(abs(np.subtract.outer(np.arange(4), np.arange(4)))),
        disputes=[(k, a[k], b[k]) for k in keys if a[k] != b[k]],
    )


def annotate(folder, judge):
    ds = dataset("extended_v2")
    path = folder / (judge + ".json")
    rows = [(q["id"], i) for q in ds.queries for i in ds.labels[q["id"]]]
    random.Random(judge).shuffle(rows)
    state = (
        json.loads(path.read_text("utf8"))
        if path.exists()
        else dict(checksum=ds.checksum, judge=judge, ratings={}, pos=0)
    )
    if state["checksum"] != ds.checksum:
        raise ValueError("Разные версии")
    ratings = state["ratings"]
    questions = {q["id"]: q["text"] for q in ds.queries}
    while True:
        q, i = rows[state["pos"]]
        print(
            f"{state['pos'] + 1}/{len(rows)} · оценено {len(ratings)}",
            questions[q],
            ds.docs[i]["text"],
            sep="\n",
        )
        cmd = input("0–3 оценить, p назад, n вперёд, e экспорт, q выход > ")
        if cmd == "q":
            break
        if cmd == "e":
            with path.with_suffix(".tsv").open("w", encoding="utf8", newline="") as f:
                w = csv.writer(f, delimiter="\t")
                w.writerow(["query_id", "document_id", "relevance"])
                for key, v in ratings.items():
                    w.writerow([*key.split("/"), v])
            continue
        if cmd in ("0", "1", "2", "3"):
            ratings[q + "/" + i] = int(cmd)
        elif cmd not in ("p", "n"):
            continue
        state["pos"] = min(len(rows) - 1, max(0, state["pos"] + (-1 if cmd == "p" else 1)))
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state), encoding="utf8")
        tmp.replace(path)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("judges", nargs="+")
    a = p.parse_args()
    folder = Path("annotations")
    folder.mkdir(exist_ok=True)
    if not all(j.isalnum() for j in a.judges):
        p.error("Только буквы и цифры")
    if len(a.judges) == 1:
        annotate(folder, a.judges[0])
    elif len(a.judges) == 2 and len(set(a.judges)) == 2:
        left, right = [json.loads((folder / (j + ".json")).read_text("utf8")) for j in a.judges]
        if left["judge"] == right["judge"] or left["checksum"] != right["checksum"]:
            p.error("Проверьте версии и судей")
        print(json.dumps(agreement(left["ratings"], right["ratings"]), indent=2))
    else:
        p.error("Один или два разных идентификатора")
