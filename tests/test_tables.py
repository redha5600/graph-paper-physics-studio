"""Tables as people really save them, and what must never happen: a reading changed or dropped without a word."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import figure_mode as fm
import graph_paper_core as gpc


class Tables(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def file(self, name: str, text: str, encoding: str = "utf-8") -> Path:
        p = Path(self.tmp.name) / name
        p.write_bytes(text.encode(encoding))
        return p

    def both(self, p: Path) -> tuple:
        """The two readers of the program: for the sheet, and for the report figure."""
        a = gpc.load_xy(p)
        s = fm.rows_to_figure_spec(fm.read_table_rows(p))["panels"][0]["series"][0]
        self.assertEqual((a["x"], a["y"]), (s["x"], s["y"]))
        return a["x"], a["y"]

    def test_a_thousand_is_a_thousand(self) -> None:
        self.assertEqual(self.both(self.file("a.csv", 'V,N\n100,"1,111"\n200,"12,345"\n')), ([100, 200], [1111, 12345]))

    def test_decimal_commas(self) -> None:
        self.assertEqual(self.both(self.file("a.csv", "x;y\n0,1;2,5\n0,2;3,5\n")), ([0.1, 0.2], [2.5, 3.5]))
        self.assertEqual(self.both(self.file("b.tsv", "x\ty\n0,111\t2,5\n0,2\t3,5\n")), ([0.111, 0.2], [2.5, 3.5]))

    def test_arabic_digits_and_an_old_code_page(self) -> None:
        self.assertEqual(self.both(self.file("a.csv", "الجهد;العدّ\n٠٫١;٢٥\n٠٫٢;٣٥\n", "utf-8-sig")), ([0.1, 0.2], [25, 35]))
        p = self.file("b.csv", "الجهد,العد\n1,25\n2,35\n", "cp1256")
        self.assertEqual(self.both(p), ([1, 2], [25, 35]))
        self.assertEqual(gpc.load_xy(p)["xlabel"], "الجهد")

    def test_lines_that_are_not_readings_are_counted(self) -> None:
        p = self.file("a.csv", "x,y\n1,10\nfault,\n2,20\n3,nan\n4,40\n")
        t = gpc.load_xy(p)
        self.assertEqual((t["x"], t["left"]), ([1, 2, 4], 2))
        r = subprocess.run([sys.executable, str(ROOT / "figure_ai_api.py"), "--input", str(p), "--out", str(p.with_name("f")), "--dpi", "60"], capture_output=True, text=True, encoding="utf-8")
        self.assertIn("2 line(s)", json.loads(r.stdout)["warning"])


if __name__ == "__main__":
    unittest.main()
