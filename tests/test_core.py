import math
import unittest

from backend.repository import dataset
from ml.evaluation import contrast, measure
from ml.preprocessing import Config, tokens, trace
from ml.search import BM25


class Core(unittest.TestCase):
    def test_math(self):
        r = measure([(1, 1), (2, 0.5)], {2: 2, 3: 1}, 3)
        self.assertEqual(
            r,
            dict(
                nDCG=(3 / math.log2(3)) / (3 + 1 / math.log2(3)),
                Precision=1 / 3,
                Recall=0.5,
                F1=0.4,
                HitRate=1,
                MRR=0.5,
                MAP=0.25,
            ),
        )
        self.assertFalse(any(measure([], {}).values()))
        self.assertRaises(ValueError, measure, [], {}, 0)

    def test_contrasts(self):
        v = [2 * (i & 1) + 3 * bool(i & 2) + 4 * ((i & 3) == 3) for i in range(16)]
        self.assertEqual(contrast(v, 1), 4)
        self.assertEqual(contrast(v, 1, 2), 4)

    def test_masks(self):
        for m in range(16):
            self.assertEqual(Config.from_mask(m).mask(), m)
        for m in (-1, 16, False):
            self.assertRaises(ValueError, Config.from_mask, m)
        c = Config(tokenizer="tech")
        line = "C++ C# .NET Node.js B-tree TF-IDF HTTP/2 SQL-запрос Python 3.12 REST API k-means BM25"
        self.assertEqual(list(tokens("«" + line + "» — !", c)), line.split())
        self.assertRaises(ValueError, c.mask)
        self.assertEqual(
            tokens(" Ёж  в доме", Config.from_mask(5, normalize_yo=True)),
            ("еж", "доме"),
        )
        self.assertEqual(
            trace("о домах", Config.from_mask(7, after=True, custom=("дом",)))[
                "tokens"
            ],
            [],
        )
        self.assertTrue(tokens("домами", Config(stemming=True)))
        self.assertRaises(
            ValueError, trace, "a", Config(stemming=True, lemmatization=True)
        )

    def test_rank(self):
        for algo in ["BM25", "TF-IDF", "Boolean"]:
            m = BM25({2: "a a b", 1: "a a b", 3: ""}, 0, algorithm=algo)
            self.assertEqual(m.df["a"], 2)
            e = m.explain("a b", 1)
            self.assertEqual(e["terms"][0]["tf"], 2)
            self.assertAlmostEqual(e["score"], m.rank("a b")[0][1])
            self.assertEqual(m.rank("a")[0][0], 1)
            for q in ("", "  ", "x"):
                self.assertFalse(m.rank(q))
            self.assertEqual(m.rank("a"), m.rank("a a"))
            self.assertEqual(m.get_statistics()["postings"], 4)
        for docs, k, b in [({}, 1, 0.1), ({1: "x"}, 0, 0.5), ({1: "x"}, 2, 1.1)]:
            self.assertRaises(ValueError, BM25, docs, 0, k, b)

    def test_groups(self):
        d = dataset("extended")
        self.assertEqual(len(d.docs), 300)
        self.assertFalse(
            {q["group"] for q in d.select()} & {q["group"] for q in d.select("test")}
        )
