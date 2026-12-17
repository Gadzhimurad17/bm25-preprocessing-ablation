import unittest
from math import log, log2

from backend.service import SearchService
from ml.evaluation import metrics
from ml.search import BM25, tokenize


class Tests(unittest.TestCase):
    def test_score(self):
        model = BM25({1: "кот", 2: "пёс"}, 0)
        self.assertAlmostEqual(model.rank("кот")[0][1], log(2))
        self.assertEqual(model.rank("кит"), [])

    def test_tokens(self):
        self.assertEqual(tokenize("В графах!", 15), ["граф"])
        self.assertEqual(tokenize("В графах!", 0), ["В", "графах!"])

    def test_metrics(self):
        self.assertEqual(metrics([(2, 3), (1, 1)], {1}), (1 / log2(3), 0.5, 1))

    def test_experiment(self):
        service = SearchService()
        self.assertEqual(len(service.report["rows"]), 16)
        self.assertFalse(service.search("и в", 15)["hits"])
        with self.assertRaises(ValueError):
            service.search("слово", -1)
