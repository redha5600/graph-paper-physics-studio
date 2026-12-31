<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/banner_dark.jpg">
  <img src="docs/images/banner_light.jpg" alt="Kankoon, beside readings with their error bars, the fitted line and the triangle of its slope">
</picture>

# Graph Paper & Digital Figure Physics Studio

**English** · [العربية](README.ar.md) · [What is new](CHANGELOG.md) · [All the options](AI_GUIDE.md)

![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue)
[![Tests](https://github.com/redha5600/graph-paper-physics-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/redha5600/graph-paper-physics-studio/actions/workflows/ci.yml)
![License](https://img.shields.io/badge/License-MIT-yellow)

From a table of lab readings to a graph for the report, in two ways:

- **On graph paper, at true scale.** An A4 PDF where 1 cm in the file is 1 cm on the sheet, on real graph paper or with the grid printed. The photopeak or the straight line is worked out and drawn, with the steps for the report.
- **As a figure in the report.** One to three panels, log axes, least-squares fits, photopeak FWHM and counting statistics, as PNG and vector PDF.

| On graph paper | In the report |
|---|---|
| ![A sheet of graph paper](docs/images/paper_a4_example.png) | ![A report figure](docs/images/digital_figure_example.png) |

## Get it
With Python 3.10 or newer and Git (or **Code → Download ZIP** on this page, and open a terminal in the folder):
```
git clone https://github.com/redha5600/graph-paper-physics-studio
cd graph-paper-physics-studio
python -m pip install -r requirements.txt
```

## From your readings to the sheet
Two columns in a `.csv` or an Excel `.xlsx`, with their titles in the first line (`L.L (volt), C/R`):
```
python graph_on_paper.py examples/spectrum_730V.csv --analysis photo_peak --peak-from 1.5
```
It chooses a round scale that fills the sheet, draws the graph, and prints the steps:
```
P.P / 2 = 772 / 2 = 386
E1 = 1.9 + (386 − 178) / (772 − 178) × 0.1 = 1.94 volt
E2 = 2.1 + (387 − 386) / (387 − 55) × 0.1 = 2.10 volt
FWHM = ΔE = E2 − E1 = 2.10 − 1.94 = 0.16 volt
```
<p align="center"><img src="docs/images/from_csv.png" alt="The sheet: a gamma spectrum with its photopeak, half height and width marked" width="420"></p>

| To | Add |
|---|---|
| measure a photopeak, past the noise at the start | `--analysis photo_peak --peak-from 1.5` |
| take away the background under the peak first | `--background 1.7,2.3` (one x on each side of it) |
| find the best straight line | `--analysis linear_fit` |
| use other columns of the table | `--columns 2,3` |
| draw several series on one sheet | `--columns 1,2,3,4 --ylabel "C/R"` |
| put x along the long side | `--landscape` |
| print on real graph paper | `--real-paper` |

Beside the PDF, `<name> - graph.json` holds everything that was drawn: change it and draw it again.

### Several series on one sheet
```
python graph_on_paper.py examples/three_voltages.csv --columns 1,2,3,4 --ylabel "C/R"
```
<p align="center"><img src="docs/images/three_series.png" alt="Three gamma spectra on one sheet: the photopeak moves right as the high voltage grows" width="420"></p>

The photopeak of a NaI(Tl) detector moves to the right as its high voltage is raised from 730 to 750 V. Two of these series are shorter than the third: a series is drawn without its empty cells, and the program says how many there were.

## Print it at true scale
Print the PDF at **A4, Actual size (100 %)**. Once for each printer, print the calibration page and correct `settings.json` by what your ruler says:
```
python graph_on_paper.py --calibrate
```

## Report figures
```
python graph_on_paper.py examples/digital_demo_conductivity.json
python figure_ai_api.py --input examples/spectrum_730V.csv --out spectrum --kind line+points --peak-from 1.5
```
With `--fit linear` it draws the best straight line. Mathematics goes in the titles between two `$`; in PowerShell and bash write such a title in single quotes, `--xlabel '$10^3/T$'`, or the shell takes `$1` for a variable of its own.

Every key of these files is in [AI_GUIDE.md](AI_GUIDE.md).

## Good to know
- The axes of the sheet are linear. For a log graph, put the logarithm in a column of the table, or draw a report figure (`"ylog": true`).
- Without `--background`, the photopeak is measured from zero, as many laboratory sheets ask.
- On the sheet the photopeak is worked out as on paper: E1 and E2 are rounded first, and FWHM is their difference (0.16 volt above), with σ = FWHM / 2.36. A report figure rounds nothing on the way, and gives 0.165 for the same readings.
- E max and P.P are the highest reading, not the top of the smooth curve, which may rise a little above it between two readings.
- Arabic titles need matplotlib 3.11, which `pip` installs on Python 3.11 or newer.

## Tests
```
python -m unittest discover tests -v
```
The program was tested against the photopeaks of two nuclear laboratory experiments, and against peaks and lines of known width and slope.

## Author
**Ridha Abbas Ibrahim Al-Musawi**, fourth-year physics student, Al-Nahrain University, Baghdad · ORCID [0009-0002-3692-4670](https://orcid.org/0009-0002-3692-4670) · to cite this program: [CITATION.cff](CITATION.cff)

I needed this for my own studies, and I hope it helps other students too. It was built by artificial intelligence (AI), and I reviewed it.

<sub>Kankoon, on the banner, is the name that stands over all my projects.</sub>
