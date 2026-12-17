import json
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.repository import ROOT, dataset, read_dataset
from experiments.study import freeze, heldout, study


class Study(unittest.TestCase):
    def test_report(self):
        d = dataset("external")
        r = study(d)
        self.assertEqual(len(r["errors"]), len(d.select()))
        self.assertEqual(len(r["interactions"]), 42)
        self.assertIn("tests", heldout(d, freeze(r), 42))

    def test_bad_data(self):
        with TemporaryDirectory() as t:
            folder = Path(t) / "sample"
            shutil.copytree(ROOT / "data/external", folder)
            path = folder / "queries.jsonl"
            rows = path.read_text("utf8").splitlines()
            for line in [
                "",
                rows[1],
                json.dumps({**json.loads(rows[0]), "id": ""}),
                json.dumps({**json.loads(rows[0]), "split": "test"}),
            ]:
                path.write_text("\n".join([line] + rows[1:]), encoding="utf8")
                self.assertRaises(ValueError, read_dataset, folder)
            path.write_text("\n".join(rows), encoding="utf8")
            rel = folder / "qrels.tsv"
            lines = rel.read_text("utf8").splitlines()
            for x in [lines[1][:-1] + "7", "q\td\t1", lines[2]]:
                rel.write_text("\n".join([lines[0], x] + lines[2:]), encoding="utf8")
                self.assertRaises(ValueError, read_dataset, folder)


class External(unittest.TestCase):
    def test_conversion(self):
        from experiments.import_external import convert

        with TemporaryDirectory() as t:
            folder = Path(t)
            for name, text in [
                ("documents", "a\tЗаголовок\tСлово"),
                ("development", "1\tключ\tg1"),
                ("test", "2\tтекст\tg2"),
                ("qrels", "1\t0\ta\t1\n2\t0\ta\t2"),
            ]:
                (folder / (name + ".tsv")).write_text(text, encoding="utf8")
            convert(folder, folder / "sample", "test")
            self.assertEqual(len(read_dataset(folder / "sample").queries), 2)
