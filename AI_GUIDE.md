# AI Agent Guide (`AI_GUIDE.md`)

Use `figure_ai_api.py` to inspect the exact schema or render digital report figures directly from JSON or Excel (`.xlsx`)/CSV:

```powershell
# Schema
python figure_ai_api.py --schema

# Render from JSON spec
python figure_ai_api.py --spec examples/digital_demo_conductivity.json --out out/plot

# Render from Excel (.xlsx) or CSV directly
python figure_ai_api.py --input readings.xlsx --out out/plot --kind points --marker o --fit linear --width 168 --height 78 --xlabel "$10^3/T\ (\mathrm{K}^{-1})$" --ylabel "$\ln\sigma$"
```

- A table straight to a sheet of graph paper: `python graph_on_paper.py readings.csv --analysis photo_peak --peak-from 1.5` (or `linear_fit`). It writes the PDF and `readings - graph.json`, the spec to change and draw again.
- Lines of a table that are not numbers are left out **and counted**: read the `warning` in the answer.
- Core files: `graph_on_paper.py` (A4 paper mode + `tables` + `"mode": "figure"` dispatch), `figure_mode.py` (digital renderer + stdlib `.xlsx` reader + STIX LaTeX guard), `graph_paper_core.py` (FWHM & OLS analytics), `figure_ai_api.py` (headless CLI/JSON bridge).
- Verification: `PYTHONUTF8=1 python -m unittest discover tests -v`.
- Keep plot axis/legend labels in English or LaTeX mathtext (raw Arabic inside Matplotlib is unshaped without extra libraries).
