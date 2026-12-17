import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.repository import ROOT, dataset
from backend.schemas import Params
from backend.server import app
from backend.service import execute, index
from experiments.annotation import agreement
from experiments.diagnostics import bounds
from experiments.run import fingerprint, validate
from experiments.study import study
from ml.preprocessing import Config, tokenize, trace
from ml.search import BM25
from ml.statistics import exact_sign, holm, paired


class Protocol(unittest.TestCase):
    def test_dev_only(self):
        with TemporaryDirectory() as d:
            subprocess.run(
                [sys.executable, "experiment.py", "--dataset", "extended_v2", "--export", d],
                check=True,
                stdout=subprocess.DEVNULL,
                cwd=ROOT,
            )
            files = list(Path(d).glob("*/*.json"))
            self.assertNotIn("test.json", [p.name for p in files])
            self.assertNotIn("frozen.json", [p.name for p in files])
            report = json.loads(next(p for p in files if p.name == "report.json").read_text("utf8"))
            self.assertTrue(all(q["split"] == "development" for q in report["queries"]))

    def test_plan(self):
        plan = json.loads((ROOT / "results/extended_v2/frozen.json").read_text("utf8"))
        ds = dataset("extended_v2")
        self.assertEqual(fingerprint(), plan["code"])
        validate(plan, ds, plan)
        self.assertRaises(ValueError, validate, dict(plan, k=3), ds, plan)
        self.assertRaises(ValueError, validate, plan, dataset("extended"), plan)
        self.assertEqual(len(ds.docs), 500)
        self.assertEqual(len(ds.select()), 105)
        self.assertFalse(
            {q["group"] for q in ds.select()} & {q["group"] for q in ds.select("test")}
        )

    def test_repro(self):
        client = TestClient(app)
        for name in ["extended", "extended_v2"]:
            data = client.get("/api/experiments/" + name).json()
            self.assertNotIn("heldout", data)
            score = study(dataset(name))
            for a, b in zip(data["rows"], score["rows"], strict=True):
                for m in ("nDCG", "Recall", "MRR", "MAP", "Precision", "HitRate", "F1"):
                    self.assertAlmostEqual(a[m], b[m], 12)
            q = dataset(name).select("test")[0]
            self.assertIsNone(
                client.post("/api/explain", json=dict(q=q["text"], dataset=name)).json()["metrics"]
            )
            self.assertTrue(client.get("/api/experiments/" + name + "/final").json()["count"])

    def test_cache(self):
        with TemporaryDirectory() as t:
            root = Path(t)
            import shutil

            shutil.copytree(ROOT / "data/extended", root / "data/extended")
            with patch("backend.repository.ROOT", root):
                old = dataset("extended")
                path = root / "data/extended/metadata.json"
                path.write_text('{"version":3}')
                self.assertNotEqual(old.checksum, dataset("extended").checksum)
            args = ("original", "test", Config(), 1.5, 0.75, "BM25")
            self.assertIs(index(*args, "a"), index(*args, "a"))
            self.assertIsNot(index(*args, "a"), index(*args, "b"))


class Inference(unittest.TestCase):
    def test_exact(self):
        self.assertEqual(exact_sign([1, 1, 1]), 0.25)
        self.assertEqual(exact_sign([1, -1]), 1)
        self.assertRaises(ValueError, exact_sign, [])
        self.assertRaises(ValueError, paired, [float("nan")], [0], 1)
        v = paired([0, 0, 1], [1, 1, 2], 0)
        self.assertAlmostEqual(v["mean"], 1 / 3)
        self.assertEqual(v["ci"], [0, 1])
        self.assertEqual(v, paired([0, 0, 1], [1, 1, 2], 0))
        self.assertEqual(paired([0] * 17, list(range(17)), 1)["p"], 1)
        a = [dict(p=x) for x in [0.04, 0.01, 0.02]]
        holm(a)
        self.assertEqual([x["holm"] for x in a], [0.04, 0.03, 0.04])

    def test_agreement(self):
        a = {0: 1, 1: 2}
        self.assertEqual(agreement(a, a)["linear"], 1)
        self.assertEqual(agreement(a, {0: 2, 1: 1})["kappa"], -1)

    def test_recall(self):
        self.assertEqual(
            bounds([1, 5, 8, None], 2), dict(recall=0.25, coverage=0.75, upper=0.5, gap=0.25)
        )
        self.assertRaises(ValueError, bounds, [], 5)

    def test_trace(self):
        for mask in range(16):
            text = "🐍 ГРАФЫ, в Python 3.12"
            c = Config.from_mask(mask)
            self.assertEqual(trace(text, c)["tokens"], tokenize(text, mask))
            docs = {"a": text, "b": "В Python"}
            m = BM25(docs, mask)
            for i, v in m.rank("Python графы"):
                self.assertAlmostEqual(m.explain("Python графы", i)["score"], v)
            self.assertEqual(m.rank_grid("Python", 0.5, 0), BM25(docs, mask, 0.5, 0).rank("Python"))
        self.assertRaises(ValueError, m.rank_grid, "x", 0, 0.5)
        from dataclasses import replace

        ds = replace(dataset("original"), docs={1: dict(text=text, title="")})
        result = execute(Params(q="Python"), ds, True)["results"][0]
        self.assertEqual(text[slice(*result["spans"][0])], "Python")
