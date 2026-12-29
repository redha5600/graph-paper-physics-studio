# Changelog

Versions follow [Semantic Versioning](https://semver.org). Before 1.0 the Python functions may still change between versions; the JSON specs of 0.1.0 keep working.

## 0.4.1 (2026-12-30)

### Fixed
- **Grouped statistics of measurements lost readings.** The intervals were made for counts; for values such as 1.1, 1.4, 1.7 they left gaps between them, most readings fell in the gaps, and the mean came out below every reading. Whole numbers are grouped as before.
- **The Gaussian over a histogram of fractions** (`"frac": true`) was as many times too high as there are readings, and over the density (`"draw": "wn"`) too.
- **The smooth peak through readings that are not equally apart** was too narrow, or too wide: it was worked out as if they were.
- A report figure from a table whose first column is words or times stopped with "No numeric Y columns". The first column that holds numbers is x now, and what was passed over is named. A line whose x was not a number was left out without being counted.
- With several series on a sheet, the warning says which one has empty cells; it read as if whole lines were lost.
- **The title of the y axis was cut at the edge** of some report figures, where the numbers of the axis had become wider after the page was laid out.
- W max has its unit (volt⁻¹). The axis of the conductivity example reads ln(σ / Ω⁻¹ m⁻¹).

### Changed
- The README begins with how to get the program, its commands all run on files that are here, and its pictures are what those commands draw.

## 0.4.0 (2026-12-24)

### Added
- **`--background X1,X2`** takes the background away before the photopeak is measured: the straight line between the readings at two x, one on each side of the peak. It is drawn on the sheet and written in the steps. A peak made 25.9 keV wide, on a sloping background, was given as 34.5 without this and is 26.2 with it.
- **Several series on one sheet:** `--columns 1,2,3,4` is x and up to four y, each with its colour, its mark and its name in the box. `examples/three_voltages.csv` is a real example.
- `--xlabel` and `--ylabel`, to give an axis another title than the table's.
- A warning when Arabic text would come out wrong, and what to do. With matplotlib 3.11 Arabic titles are simply right; the guide said they were not.

### Fixed
- **A table with an empty column** (the first, or one between x and y, as copied from Excel) gave "fewer than two readings". Such a column is passed over now.
- **A table with a title in the first cell**, or with a column of words or times beside the readings, gave the same error. The first two columns that hold numbers are x and y now, and what was passed over is named.
- On a computer without Times New Roman, Arabic letters were empty boxes.

### Changed
- The README is in the order in which one uses the program; the tables of JSON keys moved to [AI_GUIDE.md](AI_GUIDE.md).

## 0.3.0 (2026-12-24)

### Added
- `--columns 2,3` chooses which columns of the table are x and y. A table that begins with the number of each reading (`No., V, I`) could not be drawn before without cutting that column out.

### Fixed
- **A third column was dropped without a word.** The table `No., V, I` gave a graph of V against the number of the reading, and nothing said so. It now names the two columns it drew.
- **"The highest reading is not a photopeak" now says what to do**, with a value that works for your readings: `--peak-from 0.2`. Forgetting that option failed on the example of this very program.
- A `--peak-from` above every reading is an error; it used to be ignored.
- A Word file, an old `.xls`, a damaged or unfinished `.json`, a file that is not there, and a PDF still open in another program each give one clear line, not a page of Python.

### Changed
- In Python, `from_table()` returns a list of warnings instead of the number of lines left out.

## 0.2.0 (2026-12-24)

### Added
- **From a table to the sheet in one command:** `python graph_on_paper.py readings.csv` reads two columns (`.csv`, `.tsv`, `.txt`, `.xlsx`), chooses a round scale that fills the sheet, and writes the PDF and the spec to change it by. `--analysis photo_peak` or `linear_fit` works out the numbers, draws them, and prints the steps for the report. Also `--peak-from`, `--landscape`, `--real-paper`.
- `--settings FILE`, for another paper or another printer.
- `examples/spectrum_730V.csv`, a real NaI(Tl) spectrum to try it on.
- Ten more tests; they run on Windows and Linux.

### Fixed
- **A number written `1,111` was read as 1.111**, a thousand times too small and without a warning. It is 1111 now; `1,11` and `0,111` are still decimal commas.
- **A table saved as `0,1;2,5`** (semicolons between the columns, commas in the numbers) could not be read.
- **The photopeak was always given in "volt"**, even on an axis in keV. The unit and the names now come from the axis titles.
- **E1, E2 and FWHM were always rounded to 0.01.** A peak 0.0214 MeV wide was reported as 0.02. The decimals now follow the spacing of the readings.
- **The least-squares line** was drawn from the first reading to the last as they were written, so a table that was not sorted got a short line. It now spans them all.
- **A damaged `settings.json` was ignored in silence** and the graph printed in the wrong place. It is now an error.
- Numbers on the axes: `2e-07` was printed as `0`, and `1234567` as `1.23457e+06`.
- Readings from 300 to 330 were squeezed into the last 2 cm of the axis; the axis now begins near them.
- `pip install .` failed.

### Changed
- The calibration page is `calibration.pdf`, and a preview is `<name> - preview.pdf` (the names were Arabic).
- Messages of the analysis are in English.
- The line under the grid says "Smooth curve", not "MATLAB curve": the curve is this program's own.
- In Python, `parse_pasted_xy()` returns a dictionary (`x`, `y`, `xlabel`, `ylabel`, `left`), and `load_csv_xy()` became `load_xy()`, which also reads `.xlsx`.
- matplotlib is loaded only when a report figure is drawn.

## 0.1.0 (2026-12-19)

- First version: graphs at true scale on A4 graph paper with a calibration page, report figures (panels, log axes, fits, photopeak FWHM, counting statistics), and a command line for scripts and AI assistants.
