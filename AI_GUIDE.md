# All the options

For people who want every key, and for AI agents that drive the program.

Use `figure_ai_api.py` to inspect the exact schema or render digital report figures directly from JSON or Excel (`.xlsx`)/CSV:

```powershell
# Schema
python figure_ai_api.py --schema

# Render from JSON spec
python figure_ai_api.py --spec examples/digital_demo_conductivity.json --out out/plot

# Render from Excel (.xlsx) or CSV directly
python figure_ai_api.py --input readings.xlsx --out out/plot --kind points --marker o --fit linear --width 168 --height 78 --xlabel '$10^3/T\ (\mathrm{K}^{-1})$' --ylabel '$\ln\sigma$'
```

- A table straight to a sheet of graph paper: `python graph_on_paper.py readings.csv --analysis photo_peak --peak-from 1.5` (or `linear_fit`). Also `--background 1.7,2.3` (subtract a straight background), `--columns 1,2,3,4` (x and several y on one sheet), `--xlabel`, `--ylabel`. It writes the PDF and `readings - graph.json`, the spec to change and draw again.
- Lines of a table that are not numbers are left out **and counted**: read the `warning` in the answer.
- Core files: `graph_on_paper.py` (A4 paper mode + `tables` + `"mode": "figure"` dispatch), `figure_mode.py` (digital renderer + stdlib `.xlsx` reader + STIX LaTeX guard), `graph_paper_core.py` (FWHM & OLS analytics), `figure_ai_api.py` (headless CLI/JSON bridge).
- Verification: `PYTHONUTF8=1 python -m unittest discover tests -v`.
- Arabic labels are written properly by matplotlib 3.11 or newer; do not mix Arabic and `$...$` in one label. The program warns in both cases.

## The JSON of a graph
### Paper Mode (`graph_on_paper.py`)
| Key | Meaning |
|---|---|
| `x`, `y` | Data series arrays (linear axes) |
| `x0`, `xstep`, `y0`, `ystep` | Origin values and units per **1 cm** |
| `ox`, `oy` | Origin offset in cm from grid bottom-left (default `2, 2`) |
| `landscape` | `true` rotates frame 90° clockwise for long-side X axis |
| `grid` | `"print"` draws a full mm/cm/5-cm grid for plain white paper |
| `box`, `tables` | White callout box and embedded readings table (`u`, `v`, `cols`, `rows`) |
| `series` | Other series on the same sheet: `x`, `y`, `name`, `line_color`, `marker` |

### Digital Mode (`"mode": "figure"` → `figure_mode.py`)
| Key | Meaning |
|---|---|
| `width_mm`, `height_mm`, `dpi` | Exact figure dimensions (default `168 × 70 mm`, `300 dpi`) |
| `palette` | `"matlab"`, `"vibrant"`, `"classic"`, or `"mono"` |
| `panels` | 1–3 panels with `series`, `fits` (`linear`/`exp_inv`), `hist`, `spans`, `vlines`, `hlines`, `top_axis`, `xlog`, `ylog` |
| `series[].kind` | `"points"` (scatter), `"line+points"`, `"line"`, `"bars"`, `"sticks"` |
| `hist` | `values`, `k` intervals, `draw`, `frac`, `gaussian`. Whole numbers are taken as counts; with any fraction among them the intervals touch |
| `series[].peak` | `{"from": x_min, "bar": true}` computes `P.P`, `Emax`, `E1`, `E2`, `FWHM`, `R` |

The complete schema: `python figure_ai_api.py --schema`.
