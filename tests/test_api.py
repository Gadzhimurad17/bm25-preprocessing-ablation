import unittest

from fastapi.testclient import TestClient

from backend.server import app


class API(unittest.TestCase):
    def test_search(self):
        c = TestClient(app)
        self.assertEqual(len(c.get("/api/report").json()["rows"]), 16)
        for path in [
            "health",
            "configurations",
            "datasets",
            "experiments/extended",
            "experiments/extended/export",
            "experiments/original/errors",
        ]:
            self.assertEqual(c.get("/api/" + path).status_code, 200)
        for q in ["q=x&mask=22", "q=x&mask=1&b=2", "q=x&mask=1&k=2", "q=%20&mask=0"]:
            self.assertEqual(c.get("/api/search?" + q).status_code, 422)
        p = dict(q="вершины графа")
        self.assertTrue(c.post("/api/preprocess", json=p).json()["alternatives"])
        a, b = c.post("/api/compare", json=dict(a=dict(**p, mask=0), b=p)).json()
        self.assertGreater(b["metrics"]["nDCG"], a["metrics"]["nDCG"])
        self.assertIsNone(c.post("/api/explain", json={"q": "<b>"}).json()["metrics"])

    def test_extended(self):
        r = TestClient(app).post("/api/explain", json={"dataset": "extended", "q": "BM25"})
        self.assertTrue(r.json()["results"][0]["id"])
