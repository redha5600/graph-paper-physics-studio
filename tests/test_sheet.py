"""From a table to the sheet: the scale, the numbers on the axes, the units, and the settings of the printer."""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import graph_on_paper as gop
import graph_paper_core as gpc

STATED = 2 * math.sqrt(2 * math.log(2))                                 # FWHM = 2.3548 sigma


def spectrum(centre: float, sigma: float, step: float, label: str) -> dict:
    xs = [round(centre + step * k, 9) for k in range(-15, 16)]
    ys = [round(900 * math.exp(-((x - centre) / sigma) ** 2 / 2) + 5) for x in xs]
    return {**gpc.default_figure_model(1), "x": xs, "y": ys, "xlabel": label, "ylabel": "N", "peak_x_min": 0}


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "graph_on_paper.py"), *map(str, args)], capture_output=True, text=True, encoding="utf-8")


class Sheet(unittest.TestCase):
    def test_units_and_decimals_follow_the_readings(self) -> None:
        for centre, sigma, step, unit in ((662, 11, 4, "keV"), (1.06, 0.009, 0.004, "MeV"), (2.0, 0.08, 0.05, "volt")):
            _spec, r = gpc.build_graph_spec(spectrum(centre, sigma, step, f"E ({unit})"))
            said = r["box_results"][-1]
            self.assertTrue(said.endswith(unit), said)
            self.assertAlmostEqual(r["FWHM"] / (STATED * sigma), 1, delta=0.03)
            self.assertNotIn("volt" if unit != "volt" else "keV", r["steps_text"])

    def test_every_reading_is_on_the_sheet_and_fills_it(self) -> None:
        for xs in ([300, 310, 320, 330], [-5, 0, 5], [1e-6, 2e-6, 3e-6], [7, 7.001, 7.002], [1000, 250000, 900000]):
            fig = {**gpc.default_figure_model(1), "x": xs, "y": [2 * x for x in xs], "analysis_type": "none", "curve_mode": "straight"}
            spec, _ = gpc.build_graph_spec(fig)
            drawn, bad = gop.build_figure(spec)
            gop.plt.close(drawn)
            self.assertEqual(bad, [], xs)
            self.assertGreater((max(xs) - min(xs)) / spec["xstep"], 5, (xs, spec["xstep"]))      # more than 5 cm of the 18
            self.assertIn(round(spec["xstep"] / 10 ** math.floor(math.log10(spec["xstep"]) + 1e-9), 6), (1, 2, 2.5, 5))

    def test_numbers_on_the_axes(self) -> None:
        self.assertEqual([gop.fmt(v) for v in (0.3, 1234567, -40, 2.5)], ["0.3", "1234567", "-40", "2.5"])
        self.assertEqual(float(gop.fmt(2e-7, 1e-7)), 2e-7)
        self.assertEqual(gop.fmt(1e-17, 0.1), "0")

    def test_the_line_goes_through_all_the_readings_in_any_order(self) -> None:
        xs = [3, 1, 2, 5, 4]
        fig = {**gpc.default_figure_model(1), "x": xs, "y": [2 * x + 1 for x in xs], "analysis_type": "linear_fit", "curve_mode": "straight"}
        spec, r = gpc.build_graph_spec(fig)
        self.assertEqual([[round(v, 9) for v in p] for p in spec["curve"]], [[1, 3], [5, 11]])
        self.assertAlmostEqual(r["slope"], 2)

    def test_settings(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "settings.json"
            self.assertEqual(gop.load_settings(p), gop.DEFAULT_SETTINGS)
            gop.save_settings({"grid_left_mm": 12.5}, p)
            self.assertEqual(gop.load_settings(p)["grid_left_mm"], 12.5)
            self.assertEqual([q.name for q in Path(d).iterdir()], ["settings.json"])
            p.write_text('{"grid_left_mm": 12.5, ', encoding="utf-8")                # cut in the middle: never the usual numbers instead
            with self.assertRaises(ValueError):
                gop.load_settings(p)

    def test_from_a_table_to_the_sheet(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "spectrum.csv"
            p.write_bytes((ROOT / "examples" / "spectrum_730V.csv").read_bytes())
            r = run(p, "--analysis", "photo_peak", "--peak-from", "1.5")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("FWHM = ΔE = E2 − E1 = 2.10 − 1.94 = 0.16 volt", r.stdout)
            self.assertRegex(p.with_suffix(".pdf").read_bytes()[:2000].decode("latin-1") + p.with_suffix(".pdf").read_bytes().decode("latin-1"), r"/MediaBox \[ ?0 0 595\.27\d* 841\.88\d* ?\]")
            spec = Path(d) / "spectrum - graph.json"
            self.assertEqual(json.loads(spec.read_text(encoding="utf-8"))["grid"], "print")
            again = run(spec, "--out", Path(d) / "again.pdf")                          # the spec it wrote draws the same sheet
            self.assertEqual(again.returncode, 0, again.stderr)
            strip = lambda b: re.sub(rb"/CreationDate \([^)]*\)", b"", b)
            self.assertEqual(strip(p.with_suffix(".pdf").read_bytes()), strip((Path(d) / "again.pdf").read_bytes()))
            (Path(d) / "one.csv").write_text("x,y\n1,2\n", encoding="utf-8")
            r = run(Path(d) / "one.csv")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("fewer than two readings", r.stderr)
            self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
