import argparse
import csv
import hashlib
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
    path.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False), encoding="utf8")


def tabulate(path, rows):
    with path.open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def fingerprint():
    h = hashlib.sha256()
    for folder in ["ml", "experiments", "backend"]:
        for p in sorted((ROOT / folder).glob("*.py")):
            h.update(p.read_text("utf8").encode())
    return h.hexdigest()


def seal(plan):
    return hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()


def validate(plan, ds, cfg):
    if (
        plan.get("seal") != seal({k: v for k, v in plan.items() if k != "seal"})
        or plan["dataset"] != ds.name
        or plan["checksum"] != ds.checksum
        or plan["version"] != ds.meta.get("version")
        or any(plan[k] != cfg[k] for k in ("code", "dependencies"))
    ):
        raise ValueError("Повреждён план или изменились данные, код или зависимости")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path)
    parser.add_argument(
        "--dataset",
        choices=["original", "extended", "external", "extended_v2", "miracl_ru"],
        default="original",
    )
    parser.add_argument("--export", type=Path, default=ROOT / "runs")
    parser.add_argument("--k", type=int, choices=KS, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--k1", type=float, default=1.5)
    parser.add_argument("--b", type=float, default=0.75)
    for flag in ["statistics", "benchmark", "grid-search", "all-configs"]:
        parser.add_argument("--" + flag, action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--freeze", action="store_true")
    mode.add_argument("--evaluate-test", action="store_true")
    parser.add_argument("--frozen-config", type=Path)
    args, _ = parser.parse_known_args()
    if args.config:
        cfg = json.loads(args.config.read_text("utf8"))
        parser.set_defaults(
            **{k: v for k, v in cfg.items() if k in vars(args) and k not in ["config", "export"]}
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
    cfg = {
        k: v
        for k, v in vars(a).items()
        if k not in ("config", "export", "frozen_config", "evaluate_test", "freeze")
    }
    cfg.update(
        id=run,
        python=platform.python_version(),
        commit=commit,
        checksum=ds.checksum,
        dependencies={
            version_name: version(version_name)
            for version_name in [
                r.split("==")[0] for r in (ROOT / "requirements.txt").read_text().splitlines() if r
            ]
        },
        masks=list(range(16)),
        reps=10000 if a.statistics else 0,
    )
    cfg["base_revision"] = (ROOT / "SOURCE_REVISION").read_text().strip()
    cfg["code"] = fingerprint()
    if cfg["commit"] is None:
        cfg["commit"] = cfg["base_revision"]
        cfg["commit_scope"] = "base snapshot + code fingerprint"
    if a.evaluate_test:
        if (
            not a.frozen_config
            or a.grid_search
            or a.statistics
            or a.config
            or any(
                arg.split("=")[0]
                in ("--k", "--b", "--k1", "--seed", "--benchmark", "--all-configs")
                for arg in sys.argv
            )
        ):
            parser.error("Используйте --evaluate-test --frozen-config PATH без подбора")
        plan = json.loads(a.frozen_config.read_text("utf8"))
        validate(plan, ds, cfg)
        save(out / "config.json", plan)
        result = heldout(ds, plan, plan["seed"])
        save(out / "test.json", result)
        logging.warning("Оценка %s", out)
        return
    if a.frozen_config:
        parser.error("Нужен флаг --evaluate-test")
    save(out / "config.json", cfg)
    r = study(ds, a.k, a.seed, a.statistics, a.grid_search, a.benchmark, a.k1, a.b)
    if a.freeze:
        if not ds.select("test") or ds.name == "original":
            parser.error("Нет отложенной выборки")
        plan = {
            **cfg,
            **freeze(r),
            "version": ds.meta.get("version"),
            "metric": "nDCG",
            "date": r["date"],
            "comparisons": [["base", "preprocessing"]]
            + ([["fixed_11", "tuning_11"], ["base", "joint"]] if a.grid_search else []),
        }
        save(out / "frozen.json", dict(**plan, seal=seal(plan)))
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
        writer.writerow(["mask", "lower", "lemma", "stop", "words", "ndcg5", "mrr5", "recall5"])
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
