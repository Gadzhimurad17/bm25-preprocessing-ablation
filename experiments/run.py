import argparse
import csv
import json
import logging
import platform
import subprocess
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

from backend.repository import ROOT, dataset
from ml.evaluation import KS

from .study import freeze, heldout, study


def save(path, obj):
    path.write_text(
        json.dumps(obj, ensure_ascii=False, allow_nan=False), encoding="utf8"
    )


def tabulate(path, rows):
    with path.open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path)
    parser.add_argument(
        "--dataset", choices=["original", "extended", "external"], default="original"
    )
    parser.add_argument("--export", type=Path, default=ROOT / "runs")
    parser.add_argument("--k", type=int, choices=KS, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--k1", type=float, default=1.5)
    parser.add_argument("--b", type=float, default=0.75)
    for flag in ["statistics", "benchmark", "grid-search", "all-configs"]:
        parser.add_argument("--" + flag, action="store_true")
    args, _ = parser.parse_known_args()
    if args.config:
        cfg = json.loads(args.config.read_text("utf8"))
        parser.set_defaults(
            **{
                k: v
                for k, v in cfg.items()
                if k in vars(args) and k not in ["config", "export"]
            }
        )
    a = parser.parse_args()
    start = perf_counter()
    ds = dataset(a.dataset)
    load_ms = (perf_counter() - start) * 1000
    run = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out = a.export / run
    out.mkdir(parents=True)
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, stderr=subprocess.DEVNULL, text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        commit = None
    cfg = {k: v for k, v in vars(a).items() if k not in ("config", "export")}
    cfg.update(
        id=run,
        python=platform.python_version(),
        commit=commit,
        checksum=ds.checksum,
        dependencies={
            version_name: version(version_name)
            for version_name in [
                r.split("==")[0]
                for r in (ROOT / "requirements.txt").read_text().splitlines()
                if r
            ]
        },
        masks=list(range(16)),
        reps=10000 if a.statistics else 0,
    )
    save(out / "config.json", cfg)
    r = study(ds, a.k, a.seed, a.statistics, a.grid_search, a.benchmark, a.k1, a.b)
    plan = freeze(r)
    save(out / "frozen.json", plan)
    if ds.name != "original" and ds.select("test"):
        save(
            out / "test.json",
            heldout(ds, json.loads((out / "frozen.json").read_text()), a.seed),
        )
    tabulate(out / "summary.csv", r["rows"])
    tabulate(
        out / "per_query.csv",
        [
            dict(mask=i, id=q["id"], **s)
            for i, p in enumerate(r["per"])
            for q, s in zip(r["queries"], p)
        ],
    )
    for key in ["effects", "interactions", "algorithms", "grid"]:
        if r[key]:
            tabulate(out / (key + ".csv"), r[key])
    save(
        out / "statistics.json",
        {x: r[x] for x in ["effects", "comparisons", "interactions"]},
    )
    save(out / "report.json", r)
    try:
        import resource

        rss = resource.getrusage(0).ru_maxrss
    except ImportError:
        rss = None
    save(
        out / "benchmark.json",
        dict(
            load_ms=load_ms,
            total_s=perf_counter() - start,
            peak_rss_native=rss,
            models=r["rows"],
        ),
    )
    (out / "report.md").write_text(
        f"# {ds.name} · {r['split']}\n\nМаска {r['best']}, nDCG@{a.k} = {r['rows'][r['best']]['nDCG']:.5f}. Подробности в summary.csv и report.json.\n",
        encoding="utf8",
    )
    logging.warning("Результаты %s", out)
    if len(sys.argv) == 1:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(
            ["mask", "lower", "lemma", "stop", "words", "ndcg5", "mrr5", "recall5"]
        )
        for i, row in enumerate(r["rows"]):
            writer.writerow(
                [
                    i,
                    *(int(bool(i & bit)) for bit in (1, 2, 4, 8)),
                    row["nDCG"],
                    row["MRR"],
                    row["Recall"],
                ]
            )
    else:
        sys.stdout.write((out / "summary.csv").read_text(encoding="utf8"))
