# Graph Paper & Digital Figure Physics Studio

**English** · [العربية](README.ar.md) · [🤖 AI Agent Guide](AI_GUIDE.md) · [What is new](CHANGELOG.md) · [Citation](CITATION.cff)

![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue)
![Dependencies](https://img.shields.io/badge/Deps-matplotlib%20%2B%20numpy-informational)
[![Tests](https://github.com/redha5600/graph-paper-physics-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/redha5600/graph-paper-physics-studio/actions/workflows/ci.yml)
![License](https://img.shields.io/badge/License-MIT-yellow)

A lightweight Python toolkit built for **real undergraduate physics lab reports** with two complementary modes:

1. **True-Scale A4 Graph Paper Mode (`graph_on_paper.py`)** — Generates exact **210 × 297 mm** A4 PDFs where **1 cm in the file = 1 cm on real pre-printed graph paper**, including a **calibration page** (`--calibrate`) to compensate for printer offsets (`shift_x_mm`, `shift_y_mm`), optional white-paper grids (`"grid": "print"`), embedded readings tables, and callout boxes.
2. **Digital Report Figure Mode (`figure_mode.py`)** — Produces crisp column-width (**168 × 70 mm** default) PNG (`300 dpi`) + vector PDF + `results.json` figures with multiple series/panels, scatter or curve styles, log axes, linear & `A exp(B/x)` fits, photopeak **FWHM**, grouped interval statistics + Gaussian overlays, **STIX LaTeX mathtext**, and a **zero-dependency stdlib Excel (`.xlsx`) reader**.

| True-Scale A4 Graph Paper Mode (`1 cm = 1 cm`) | Digital Report Mode (Excel · STIX LaTeX · Fit) |
|---|---|
| ![A4 Graph Paper Example](docs/images/paper_a4_example.png) | ![Digital Figure Example](docs/images/digital_figure_example.png) |

## From your readings to the sheet
Two columns in a `.csv` or an Excel `.xlsx`, with their titles in the first line (`L.L (volt), C/R`):
```
python -m pip install -r requirements.txt
python graph_on_paper.py examples/spectrum_730V.csv --analysis photo_peak --peak-from 1.5
```
It chooses a round scale that fills the sheet, draws the graph, and prints the steps for the report:
```
P.P / 2 = 772 / 2 = 386
E1 = 1.9 + (386 − 178) / (772 − 178) × 0.1 = 1.94 volt
E2 = 2.1 + (387 − 386) / (387 − 55) × 0.1 = 2.10 volt
FWHM = ΔE = E2 − E1 = 2.10 − 1.94 = 0.16 volt
```
<p align="center"><img src="docs/images/from_csv.png" alt="The sheet: a gamma spectrum with its photopeak, half height and width marked" width="420"></p>

Without `--peak-from`, a spectrum with noise at its start is answered with the value to use. For a straight line: `--analysis linear_fit`. When x and y are not the first two columns: `--columns 2,3`. For x along the long side: `--landscape`. When the sheet in the printer is real graph paper: `--real-paper`. The file `<name> - graph.json` beside the PDF holds everything that was drawn: change it and draw it again.

## Print it at true scale
Print at **A4, Actual size (100 %)**. Once for each printer, print the calibration page and correct `settings.json` by what your ruler says:
```
python graph_on_paper.py --calibrate
```

## Report figures
```
python graph_on_paper.py examples/digital_demo_conductivity.json
python figure_ai_api.py --input readings.xlsx --out out_plot --kind points --fit linear --xlabel "$10^3/T$" --ylabel "$\ln\sigma$"
```

## JSON Specification Summary
### Paper Mode (`graph_on_paper.py`)
| Key | Meaning |
|---|---|
| `x`, `y` | Data series arrays (linear axes) |
| `x0`, `xstep`, `y0`, `ystep` | Origin values and units per **1 cm** |
| `ox`, `oy` | Origin offset in cm from grid bottom-left (default `2, 2`) |
| `landscape` | `true` rotates frame 90° clockwise for long-side X axis |
| `grid` | `"print"` draws a full mm/cm/5-cm grid for plain white paper |
| `box`, `tables` | White callout box and embedded readings table (`u`, `v`, `cols`, `rows`) |

### Digital Mode (`"mode": "figure"` → `figure_mode.py`)
| Key | Meaning |
|---|---|
| `width_mm`, `height_mm`, `dpi` | Exact figure dimensions (default `168 × 70 mm`, `300 dpi`) |
| `palette` | `"matlab"`, `"vibrant"`, `"classic"`, or `"mono"` |
| `panels` | 1–3 panels with `series`, `fits` (`linear`/`exp_inv`), `hist`, `spans`, `vlines`, `hlines`, `top_axis`, `xlog`, `ylog` |
| `series[].kind` | `"points"` (scatter), `"line+points"`, `"line"`, `"bars"`, `"sticks"` |
| `series[].peak` | `{"from": x_min, "bar": true}` computes `P.P`, `Emax`, `E1`, `E2`, `FWHM`, `R` |

See [AI_GUIDE.md](AI_GUIDE.md) (or run `python figure_ai_api.py --schema`) for the complete schema.

## Honest Limitations
- **Paper mode** plots one series on linear axes (use Digital Mode for multi-series, multi-panel, log axes, fits, and histograms).
- **The scale chosen for you** is 1, 2, 2.5 or 5 times a power of ten for each centimetre, as graph paper is read; some sheets are therefore only half full.
- **The photopeak** is measured at half its height above zero, as the laboratory sheet asks; no background is subtracted.
- **Direct OS printer automation** is excluded from this cross-platform repo; export the PDF and print at **A4 · Actual Size (100%) · Single-sided · Plain Paper**.
- **Arabic text inside matplotlib plots** requires optional `arabic-reshaper` + `python-bidi` (not bundled); use English or LaTeX scientific notation inside rendered axes.

## Automated Tests
```
python -m unittest discover tests -v
```

## Citation & Development Note
- Author: **Ridha Abbas Ibrahim Al-Musawi**, fourth-year physics student, Al-Nahrain University (Baghdad) · ORCID [0009-0002-3692-4670](https://orcid.org/0009-0002-3692-4670)
- Machine-readable metadata is provided in [CITATION.cff](CITATION.cff) so releases can be archived on **Zenodo** for a citable **DOI** linked to **ORCID**.
- Built with the help of an AI assistant; tested against the photopeaks of two nuclear laboratory experiments, and against peaks and lines of known width and slope.
