import unittest

from ml.statistics import holm, paired


class Stats(unittest.TestCase):
    def test_paired(self):
        r = paired([1, 1], [1, 1], 0, 42, 100)
        self.assertEqual(r["ci"], [1, 1])
        self.assertEqual(r["p"], 1)
        self.assertIsNone(r["percent"])
        rows = [dict(p=0.03), dict(p=0.02)]
        holm(rows)
        self.assertEqual(rows[0]["holm"], 0.04)
        self.assertRaises(ValueError, paired, [], [], 1)
