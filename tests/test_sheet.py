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

    def test_the_bell_goes_through_its_three_readings_however_far_apart(self) -> None:
        for xs in ([1.9, 2.0, 2.1], [1.8, 2.0, 2.4], [1.7, 2.0, 2.05]):
            mu, sigma, amp = gpc.bell_peak_params(xs, [200, 800, 300], 1)
            for x, y in zip(xs, [200, 800, 300]):
                self.assertAlmostEqual(amp * math.exp(-((x - mu) / sigma) ** 2 / 2), y, places=6)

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

    def test_the_photopeak_on_a_background(self) -> None:
        xs = list(range(600, 725, 4))
        for slope in (-0.8, 0.0, 1.1):
            ys = [round(900 * math.exp(-((x - 662) / 11) ** 2 / 2) + 400 + slope * (x - 600)) for x in xs]
            net = gpc.analyse_photo_peak(xs, ys, background=(620, 704), xlabel="E (keV)", ylabel="N")
            raw = gpc.analyse_photo_peak(xs, ys, xlabel="E (keV)", ylabel="N")
            self.assertAlmostEqual(net["FWHM"] / (STATED * 11), 1, delta=0.03)               # the width it was made with
            self.assertAlmostEqual(net["PP"] / 900, 1, delta=0.03)
            self.assertTrue(not raw["ok"] or raw["FWHM"] > 1.2 * STATED * 11, "without it the peak is too wide")
            self.assertAlmostEqual(gpc.background_at(net, 662), 400 + slope * 62, delta=3)
            self.assertIn("Background: B = ", net["steps_text"])
            spec, _ = gpc.build_graph_spec({**gpc.default_figure_model(1), "x": xs, "y": ys, "xlabel": "E (keV)", "ylabel": "N", "peak_x_min": 0, "background": [620, 704]})
            self.assertEqual(spec["segments"][-1][:3:2], [620, 704])
        self.assertEqual(gpc.analyse_photo_peak(xs, ys, background=(620, 624))["why"], "background")
        self.assertEqual(gpc.analyse_photo_peak([1, 2, 3, 4, 5, 6], [9, 5, 3, 3, 5, 9], background=(1, 6))["why"], "background")

    def test_several_series_on_one_sheet(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "three.csv"
            p.write_bytes((ROOT / "examples" / "three_voltages.csv").read_bytes())
            r = run(p, "--columns", "1,2,3,4", "--ylabel", "C/R")
            self.assertEqual(r.returncode, 0, r.stderr)
            spec = json.loads((Path(d) / "three - graph.json").read_text(encoding="utf-8"))
            self.assertEqual((len(spec["series"]), spec["ylabel"], spec["box"]["lines"][-3:]), (2, "C/R", ["730 V", "740 V", "750 V"]))
            self.assertEqual(len({k[1] for k in spec["box"]["keys"]} & {"#0072BD", *(m["line_color"] for m in spec["series"])}), 3)
            spec["series"][1]["y"][0] = 99999                                                 # a reading off the sheet is told, whichever series it is of
            drawn, bad = gop.build_figure(spec)
            gop.plt.close(drawn)
            self.assertEqual([y for _x, y in bad], [99999])
            for args in (["--columns", "1,2,3", "--analysis", "photo_peak"], ["--columns", "1,2,3,4,5,6"], ["--background", "1,2"], ["--analysis", "photo_peak", "--background", "x"]):
                r = run(p, *args)
                self.assertNotEqual(r.returncode, 0, args)
                self.assertNotIn("Traceback", r.stderr, args)

    def test_a_column_empty_from_top_to_bottom_is_no_column(self) -> None:
        for text in ("\tV\tI\n\t1\t10\n\t2\t20", "V\t\tI\n1\t\t10\n2\t\t20"):
            r = gpc.parse_pasted_xy(text)
            self.assertEqual((r["x"], r["y"], r["xlabel"], r["ylabel"]), ([1, 2], [10, 20], "V", "I"))
        r = gpc.parse_pasted_xy("V\tI\tT\n1\t10\t100\n2\t\t200\n3\t30\t300")               # one empty cell is a reading left out, not the next column's
        self.assertEqual((r["x"], r["y"], r["left"], r["passed"]), ([1, 3], [10, 30], 1, []))

    def test_words_beside_the_readings_are_passed_over_and_told(self) -> None:
        r = gpc.parse_pasted_xy("Experiment 6\t\t\n\tV\tI\n\t1\t10\n\t2\t20")                     # a title in the first cell, the table under it and to the right
        self.assertEqual((r["x"], r["y"], r["xlabel"], r["ylabel"], r["passed"]), ([1, 2], [10, 20], "V", "I", [(1, "Experiment 6")]))
        r = gpc.parse_pasted_xy("V\tnote\tI\n1\tok\t10\n2\tok\t20")
        self.assertEqual((r["x"], r["y"], r["xlabel"], r["ylabel"], r["passed"]), ([1, 2], [10, 20], "V", "I", [(2, "note")]))
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "t.csv").write_text("time,V,I\n10:30,1,10\n10:31,2,20\n", encoding="utf-8")
            said = run(Path(d) / "t.csv").stdout
            self.assertIn('column 1 ("time") is not numbers and was passed over', said)
            self.assertNotIn("left out", said)

    def test_arabic_titles(self) -> None:
        new = hasattr(gop.matplotlib.ft2font, "__libraqm_version__")
        self.assertEqual(gop.arabic_trouble({"xlabel": "V $x$"}), "")
        self.assertEqual("" if new else "pip", gop.arabic_trouble({"box": {"lines": ["\u0627\u0644\u062c\u0647\u062f"]}}) and "pip")
        self.assertIn("$...$" if new else "pip", gop.arabic_trouble({"panels": [{"title": "\u062c\u0647\u062f $V$"}]}))

    def test_what_a_newcomer_gets_wrong(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)

            def write(name: str, text: str) -> Path:
                (d / name).write_text(text, encoding="utf-8")
                return d / name

            three = write("three.csv", "No.,V (volt),I (mA)\n1,0.5,2\n2,1.0,4\n3,1.5,6\n")
            r = run(three)
            self.assertIn('3 columns of numbers, and only the first two were drawn: "V (volt)" against "No."', r.stdout)
            r = run(three, "--columns", "2,3", "--analysis", "linear_fit")
            self.assertNotIn("WARNING", r.stdout)
            self.assertIn("= 4 ", r.stdout)                                           # I = 4 V
            spec = json.loads((d / "three - graph.json").read_text(encoding="utf-8"))
            self.assertEqual((spec["x"], spec["y"], spec["xlabel"], spec["ylabel"]), ([0.5, 1, 1.5], [2, 4, 6], "V (volt)", "I (mA)"))

            peak = d / "s.csv"
            peak.write_bytes((ROOT / "examples" / "spectrum_730V.csv").read_bytes())
            said = run(peak, "--analysis", "photo_peak").stdout                         # the noise at 0.1 volt is the highest reading
            start = re.search(r"--peak-from ([\d.]+)", said)
            self.assertIsNotNone(start, said)
            self.assertIn("0.16 volt", run(peak, "--analysis", "photo_peak", "--peak-from", start.group(1)).stdout)

            for args in ([write("a.docx", "PK")], [write("a.xls", "x")], [write("a.xlsx", "x")], [d / "none.csv"], [write("half.json", '{"x": [1], "y": [2]}')],
                         [write("bad.json", '{"x": [1,')], [write("list.json", "[1, 2]")], [write("fig.json", '{"mode": "figure"}')], [three, "--columns", "2,9"],
                         [three, "--columns", "two"], [peak, "--analysis", "photo_peak", "--peak-from", "50"], [three, "--settings", d / "bad.json"]):
                r = run(*args)
                self.assertNotEqual(r.returncode, 0, args)
                self.assertNotIn("Traceback", r.stderr, args)
                self.assertRegex(r.stderr.strip().splitlines()[-1], r"(?i)error: \S", args)


if __name__ == "__main__":
    unittest.main()
