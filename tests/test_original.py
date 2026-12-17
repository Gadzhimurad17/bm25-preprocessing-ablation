import csv
import unittest
from pathlib import Path

from backend.repository import load_data
from ml.evaluation import evaluate
from ml.search import BM25


class Regression(unittest.TestCase):
    def test_original(self):
        docs, qs = load_data()
        self.assertEqual((len(docs), len(qs)), (24, 24))
        rows = evaluate([BM25(docs, m) for m in range(16)], qs)
        with Path(__file__).with_name("original.csv").open() as f:
            expected = list(csv.reader(f))[1:]
        for row, ref in zip(rows, expected, strict=True):
            for a, b in zip(row[1:], ref[-3:], strict=True):
                self.assertAlmostEqual(a, float(b), 12)
