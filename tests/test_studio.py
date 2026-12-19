"""Standalone verification suite for Graph Paper & Digital Figure Studio."""
from __future__ import annotations

import json
import math
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import figure_ai_api as fa
import figure_mode as fm
import graph_on_paper as gop
import graph_paper_core as gpc


class TestGraphPaperPhysicsStudio(unittest.TestCase):
    def test_01_a4_exact_dimensions_and_exp06_07_fwhm_benchmarks(self) -> None:
        src = ROOT / "examples" / "source"
        if str(src) not in sys.path:
            sys.path.insert(0, str(src))
        import e67_data

        for v, (pp, emax, e1, e2, fw) in {
            730: (772, 2.0, 1.94, 2.10, 0.16),
            740: (639, 2.2, 2.13, 2.32, 0.19),
            750: (604, 2.5, 2.36, 2.58, 0.22),
        }.items():
            r = gpc.analyse_photo_peak(e67_data.LL(len(e67_data.E6[v])), e67_data.E6[v], x_min=1.5)
            self.assertEqual(r["PP"], pp)
            self.assertAlmostEqual(r["Emax"], emax, places=2)
            self.assertAlmostEqual(r["E1"], e1, places=2)
            self.assertAlmostEqual(r["E2"], e2, places=2)
            self.assertAlmostEqual(r["FWHM"], fw, places=2)

        sample = json.loads((ROOT / "examples" / "sample_test_line.json").read_text(encoding="utf-8"))
        fig, bad = gop.build_figure(sample, preview=False)
        w_in, h_in = fig.get_size_inches()
        self.assertAlmostEqual(w_in * 25.4, 210.0, places=2)
        self.assertAlmostEqual(h_in * 25.4, 297.0, places=2)
        self.assertEqual(bad, [])
        gop.plt.close(fig)

    def test_02_example_jsons_and_readings_table(self) -> None:
        for jp in sorted((ROOT / "examples" / "Exp 06").glob("*.json")):
            raw = json.loads(jp.read_text(encoding="utf-8"))
            fig, bad = gop.build_figure(raw, preview=False)
            self.assertEqual(bad, [], jp.name)
            gop.plt.close(fig)

        tbl_spec = {
            "x": [1.0, 2.0],
            "y": [10.0, 20.0],
            "x0": 0.0,
            "xstep": 1.0,
            "y0": 0.0,
            "ystep": 5.0,
            "tables": [{"u": 8.0, "v": 20.0, "cols": [2.0, 2.0], "rows": [["X", "Y"], ["1", "10"]], "title": "Data"}],
        }
        fig, bad = gop.build_figure(tbl_spec, preview=False)
        self.assertEqual(bad, [])
        gop.plt.close(fig)

    def test_03_digital_mode_fits_peaks_stats_and_guards(self) -> None:
        lf = fm.linear_fit([1.0, 2.0, 3.0], [3.0, 5.0, 7.0])
        self.assertAlmostEqual(lf["slope"], 2.0, places=6)
        self.assertAlmostEqual(lf["r2"], 1.0, places=6)

        ef = fm.exp_inv_fit([1.0, 2.0, 4.0], [2.0 * math.exp(3.0), 2.0 * math.exp(1.5), 2.0 * math.exp(0.75)])
        self.assertAlmostEqual(ef["A"], 2.0, places=5)
        self.assertAlmostEqual(ef["B"], 3.0, places=5)
        with self.assertRaises(ValueError):
            fm.exp_inv_fit([0.0, 1.0], [1.0, 2.0])

        st0 = fm.interval_stats([10, 10, 10], k=3)
        self.assertEqual(st0["sigma"], 0.0)

        pk_edge = fm.peak_fwhm([1.0, 2.0, 3.0], [100.0, 40.0, 10.0], lo=0.5)
        self.assertGreaterEqual(pk_edge["E1"], 1.0)
        self.assertIn(r"\$", fm.sanitize_mathtext("Cost $5"))

    def test_04_stdlib_xlsx_loader_and_ai_cli_bridge(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            xlsx = Path(td) / "demo.xlsx"
            with zipfile.ZipFile(xlsx, "w") as zf:
                zf.writestr(
                    "xl/sharedStrings.xml",
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                    "<si><t>X</t></si><si><t>Y</t></si></sst>",
                )
                zf.writestr(
                    "xl/worksheets/sheet1.xml",
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
                    '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c></row>'
                    '<row r="2"><c r="A2"><v>1</v></c><c r="B2"><v>3</v></c></row>'
                    '<row r="3"><c r="A3"><v>2</v></c><c r="B3"><v>5</v></c></row>'
                    '<row r="4"><c r="A4"><v>3</v></c><c r="B4"><v>7</v></c></row>'
                    "</sheetData></worksheet>",
                )
            rows = fm.read_table_rows(xlsx)
            self.assertEqual(rows[0], ["X", "Y"])
            spec = fm.rows_to_figure_spec(rows, kind="points", fit_kind="linear")
            png, res = fm.render_png_bytes(spec, dpi=100)
            self.assertTrue(png.startswith(b"\x89PNG"))
            self.assertAlmostEqual(res[0]["fits"][0]["slope"], 2.0, places=5)

            out_base = Path(td) / "cli_fig"
            proc = subprocess.run(
                [sys.executable, str(ROOT / "figure_ai_api.py"), "--input", str(xlsx), "--out", str(out_base), "--fit", "linear"],
                capture_output=True, text=True, encoding="utf-8", check=True,
            )
            payload = json.loads(proc.stdout)
            self.assertTrue(payload["ok"])
            self.assertTrue(out_base.with_suffix(".png").is_file())
            self.assertTrue(out_base.with_suffix(".pdf").is_file())
            self.assertIn("figure_mode.py", fa.build_ai_prompt(spec, ["X", "Y"], 3, lang="en"))


if __name__ == "__main__":
    unittest.main()
