"""figure_mode.py: figures for reports, the second mode of graph_on_paper.py.

graph_on_paper.py prints ONE series on A4 graph paper. This mode draws report and publication figures in a MATLAB-like
style, at the size of a report column (default 168 mm wide = the text width of an A4 page with
21 mm margins): one to three panels side by side, several series, log axes, least-squares fits, photopeak FWHM, grouped
(interval) statistics with a Gaussian, shaded bands, guide lines, labels and a second x axis.

Run it like the paper mode (graph_on_paper.py sends a spec with "mode": "figure" here):
    py graph_on_paper.py figure.json        -> figure.png (300 dpi) + figure.pdf (vector) + "figure - results.json"
or from Python:
    import figure_mode as G
    G.figure(spec, 'out/name')              # spec = the same dictionary as the JSON

A spec:
{
 "mode": "figure",
 "width_mm": 168, "height_mm": 70,          size of the whole figure
 "widths": [1.35, 1],                       relative panel widths (optional)
 "formats": ["png", "pdf"], "dpi": 300,
 "palette": "matlab" | "vibrant" | "classic" | "mono",      the order of the colours (default matlab)
 "panels": [ PANEL, PANEL ]
}
PANEL (every key optional except what you draw):
 "label": "(a)"            letter in the top-left corner;  "title": words above the panel
 "xlabel", "ylabel"        axis titles (mathtext allowed: "$\\bar{x}$")
 "xlim", "ylim"            [min, max];  "xlog", "ylog": true for log axes;  "xticks", "yticks": [values]
 "legend": "upper right"   legend place (false = none);  "legend_size": 8
 "series": [ {"x": [...], "y": [...], "kind": "line+points" | "line" | "points" | "bars" | "sticks",
              "color": 0..6 (MATLAB order) or "#hex", "open": true (white-filled markers), "marker": "o",
              "dash": "--", "width": 1.3, "size": 4.2, "label": "text",
              "bar_width": w, "tops": ["text above each stick", ...],
              "peak": {"from": 1.5, "bar": true}   photopeak: P.P = highest y with x >= from; E1, E2 at P.P/2
                                                   (linear interpolation); the label may use {PP} {Emax} {E1} {E2} {FWHM} {R}
            } ]
 "hist": [ {"values": [...], "k": 5, "draw": "bars" | "points" | "wn", "frac": false, "color": 0, "label": "...",
            "gaussian": {"color": 1, "label": "..."},     Gaussian with the same mean and sigma, in counts
            "mean_line": "text"} ]                      lab rule: k equal intervals from the smallest value, width rounded
                                                         up so the largest value is inside; labels may use
                                                         {mean} {sigma} {sq} {fsd} {sem} {n} {w} {F}
 "gaussian": [ {"values": [...], "color": 0, "label": "..."} ]        the density W_n of grouped values, as one curve
 "fits": [ {"x": [...], "y": [...], "use": [true, ...], "kind": "linear" | "exp_inv",
            "range": [x1, x2], "color": 1, "dash": "-", "label": "fit: slope = {slope:.0f}"} ]
            linear:  y = slope x + intercept (least squares);  results slope, intercept, r2, slope_se
            exp_inv: y = A exp(B/x) fitted as ln y = ln A + B/x;  results A, B, B_se, r2
 "spans": [ {"x1": a, "x2": b, "color": 4, "alpha": 0.1, "text": "plateau", "ty": y} ]
 "vlines": [ {"x": v, "text": "V1 = 340 V", "ty": y, "color": "#555555", "dash": "--"} ]
 "hlines": [ {"y": v, "color": "#555555", "dash": "-", "width": 0.7} ]
 "texts": [ {"x": .., "y": .., "text": "..", "axes": false, "ha": "left", "va": "bottom", "size": 8.5,
             "color": "#555", "italic": false, "bold": false, "rot": 0} ]           axes = true: x, y from 0 to 1
 "annotate": [ {"xy": [x, y], "text": "row 15", "offset": [6, -3], "color": 1, "size": 7.6} ]
 "arrows": [ {"from": [x, y], "to": [x, y], "both": true} ]
 "top_axis": {"c": 1239.84, "label": "Photon energy (eV)", "ticks": [2.0, 2.4]}   a second x axis showing c / x
Every computed number (peaks, fits, histograms) is written to "<name> - results.json", so the figure and its numbers come
from the same run.

Also here: palettes, tables read from .xlsx / .csv / .tsv or pasted (read_table_rows, parse_clipboard_table), a spec made from a
table (rows_to_figure_spec), the picture in memory (render_png_bytes) and the results as words (format_figure_results).
matplotlib is loaded only when something is drawn.
"""
from __future__ import annotations

import csv
import io
import json
import math
import os
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

def _load_mpl():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    return plt, np

PALETTES: Dict[str, List[str]] = {
    "matlab": ["#0072BD", "#D95319", "#EDB120", "#7E2F8E", "#77AC30", "#4DBEEE", "#A2142F"],
    "vibrant": ["#1D4ED8", "#DC2626", "#059669", "#D97706", "#7C3AED", "#0891B2", "#BE123C"],
    "classic": ["#1F4E79", "#A2142F", "#2E6B1F", "#8C564B", "#4B5563", "#B45309", "#115E59"],
    "mono": ["#111827", "#4B5563", "#6B7280", "#9CA3AF", "#374151", "#1F2937", "#000000"],
}
MATLAB = PALETTES["matlab"]

RC: Dict[str, Any] = {
    "font.family": ["Times New Roman", "STIXGeneral", "DejaVu Sans"],      # the last has Arabic letters where there is no Times
    "mathtext.fontset": "stix",
    "font.size": 9.5,
    "axes.linewidth": 0.8,
    "axes.grid": True,
    "grid.color": "#d9d9d9",
    "grid.linewidth": 0.5,
    "xtick.direction": "in",
    "ytick.direction": "in",
    "xtick.top": True,
    "ytick.right": True,
    "legend.fontsize": 8.5,
    "legend.framealpha": 0.95,
    "legend.edgecolor": "#999999",
    "savefig.dpi": 300,
    "lines.linewidth": 1.3,
    "lines.markersize": 4.2,
}

_ACTIVE_PALETTE = MATLAB


def col(c: Any, default: int = 0, palette: Optional[List[str]] = None) -> str:
    pal = palette or _ACTIVE_PALETTE
    c = default if c is None else c
    return pal[c % len(pal)] if isinstance(c, int) else str(c)


class _Fmt(dict):
    def __missing__(self, k: str) -> str:
        return "{" + k + "}"


def fill(text: str | None, res: Dict[str, Any]) -> str:
    """Substitute computed metrics into a label template without clobbering LaTeX braces like \\bar{x}."""
    if not text or "{" not in text:
        return text or ""
    # Skip formatting when the string has LaTeX commands using braces and no known metric token
    if not res:
        return text
    try:
        return text.format_map(_Fmt(res))
    except (ValueError, KeyError, IndexError):
        return text


def sanitize_mathtext(text: str) -> str:
    """Guard against odd unescaped $ delimiters that break Matplotlib STIX mathtext."""
    if not text:
        return ""
    if text.count("$") % 2 == 1:
        return text.replace("$", r"\$")
    return text


# ------------------------------------------------------------------ Excel / CSV / TSV loaders
def _col_letters_to_idx(ref: str) -> int:
    letters = "".join(ch for ch in ref if ch.isalpha()).upper()
    idx = 0
    for ch in letters:
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return max(0, idx - 1)


def read_xlsx_rows(path: str | Path, sheet_index: int = 0) -> List[List[str]]:
    """Zero-dependency stdlib reader for modern Excel .xlsx files (uses openpyxl if installed)."""
    p = Path(path)
    try:
        import openpyxl  # type: ignore

        wb = openpyxl.load_workbook(p, data_only=True, read_only=True)
        ws = wb.worksheets[min(sheet_index, len(wb.worksheets) - 1)]
        rows = [["" if c is None else str(c) for c in r] for r in ws.iter_rows(values_only=True)]
        wb.close()
        return [r for r in rows if any(str(x).strip() != "" for x in r)]
    except ImportError:
        pass

    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(p, "r") as zf:
        shared: List[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            sroot = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in sroot.findall("m:si", ns):
                parts = [t.text or "" for t in si.findall(".//m:t", ns)]
                shared.append("".join(parts))

        sheets = sorted(n for n in zf.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n))
        if not sheets:
            raise ValueError("No worksheets found inside .xlsx archive.")
        target = sheets[min(sheet_index, len(sheets) - 1)]
        root = ET.fromstring(zf.read(target))
        rows: List[List[str]] = []
        for row_el in root.findall(".//m:sheetData/m:row", ns):
            cells: Dict[int, str] = {}
            max_col = -1
            for c_el in row_el.findall("m:c", ns):
                ref = c_el.attrib.get("r", "")
                ci = _col_letters_to_idx(ref) if ref else (max_col + 1)
                max_col = max(max_col, ci)
                ctype = c_el.attrib.get("t", "")
                val = ""
                if ctype == "inlineStr":
                    val = "".join(t.text or "" for t in c_el.findall(".//m:t", ns))
                else:
                    v_el = c_el.find("m:v", ns)
                    if v_el is not None and v_el.text is not None:
                        if ctype == "s":
                            si_idx = int(v_el.text)
                            val = shared[si_idx] if 0 <= si_idx < len(shared) else v_el.text
                        elif ctype == "b":
                            val = "1" if v_el.text == "1" else "0"
                        else:
                            val = v_el.text
                cells[ci] = val
            if max_col >= 0:
                row_vals = [cells.get(k, "") for k in range(max_col + 1)]
                if any(str(x).strip() != "" for x in row_vals):
                    rows.append(row_vals)
        return rows


def read_table_rows(path: str | Path, sheet_index: int = 0) -> List[List[str]]:
    """Read rows from .xlsx, .csv, .tsv, or delimited .txt files."""
    p = Path(path)
    ext = p.suffix.lower()
    if ext == ".xlsx":
        return read_xlsx_rows(p, sheet_index=sheet_index)
    raw = p.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1256", errors="replace")                  # older Excels save in the code page of the system
    return parse_clipboard_table(text)


def parse_clipboard_table(text: str) -> List[List[str]]:
    """Parse TSV/CSV rows pasted directly from Excel, WPS, or LibreOffice Calc."""
    lines = [ln for ln in (text or "").splitlines() if ln.strip()]
    if not lines:
        return []
    delim = next((d for d in ("\t", ";") if d in lines[0]), ",")        # «0,1;2,5»: a semicolon parts them, the commas are decimal points
    return [r for r in csv.reader(io.StringIO("\n".join(lines)), delimiter=delim) if any(x.strip() for x in r)]


# ------------------------------------------------------------------ analysis
def interval_stats(values: List[float], k: int = 5) -> Dict[str, Any]:
    """Grouped statistics in k equal intervals from min(values). Counts (whole numbers): each interval holds its two ends, and the
    width is a whole number, rounded up to include max. Measurements: the intervals touch, and a value on an edge is in the next one."""
    v = list(values)
    n = len(v)
    if n == 0:
        raise ValueError("interval_stats requires at least one value.")
    k = max(1, int(k))
    lo, hi = min(v), max(v)
    if all(float(x).is_integer() for x in v):
        w = max(1, math.ceil((hi - lo + 1) / k))
        iv = [(lo + j * w, lo + (j + 1) * w - 1) for j in range(k)]
        F = [sum(1 for x in v if a <= x <= b) for a, b in iv]
    else:
        w = (hi - lo) / k or 1.0
        iv = [(lo + j * w, lo + (j + 1) * w) for j in range(k)]
        F = [0] * k
        for x in v:
            F[min(k - 1, int((x - lo) / w))] += 1
    X = [(a + b) / 2.0 for a, b in iv]
    mean = sum(f * m for f, m in zip(F, X)) / n
    E = [m - mean for m in X]
    sigma = math.sqrt(sum(f * e * e for f, e in zip(F, E)) / n)
    if sigma > 0:
        Wn = [math.exp(-e * e / (2 * sigma * sigma)) / (sigma * math.sqrt(2 * math.pi)) for e in E]
    else:
        Wn = [0.0 for _ in E]
    return dict(
        n=n, lo=lo, hi=hi, w=w, iv=iv, F=F, X=X, E=E, mean=mean, sigma=sigma, Wn=Wn,
        sq=math.sqrt(max(0.0, mean)), fsd=(100.0 * sigma / mean) if mean else 0.0,
        sem=sigma / math.sqrt(n), Fs=", ".join(map(str, F)),
    )


def linear_fit(x: List[float], y: List[float]) -> Dict[str, Any]:
    """Ordinary least-squares fit: y = slope * x + intercept."""
    n = len(x)
    if n < 2:
        raise ValueError("linear_fit requires at least 2 points.")
    mx = sum(x) / n
    my = sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    if sxx == 0:
        raise ValueError("linear_fit requires distinct x values.")
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    m = sxy / sxx
    c = my - m * mx
    res = sum((b - (m * a + c)) ** 2 for a, b in zip(x, y))
    tot = sum((b - my) ** 2 for b in y)
    se = math.sqrt(res / (n - 2) / sxx) if n > 2 else 0.0
    return dict(slope=m, intercept=c, r2=1 - res / tot if tot else 1.0, slope_se=se, n=n)


def exp_inv_fit(x: List[float], y: List[float]) -> Dict[str, Any]:
    """y = A * exp(B / x), fitted as ln(y) = ln(A) + B * (1 / x)."""
    if any(a <= 0 for a in x) or any(b <= 0 for b in y):
        raise ValueError("exp_inv_fit requires strictly positive x and y values.")
    f = linear_fit([1.0 / a for a in x], [math.log(b) for b in y])
    return dict(A=math.exp(f["intercept"]), B=f["slope"], B_se=f["slope_se"], lnA=f["intercept"], r2=f["r2"], n=f["n"])


def peak_fwhm(x: List[float], y: List[float], lo: float) -> Dict[str, Any]:
    """Photopeak analysis: P.P = highest y with x >= lo; E1, E2 at P.P/2 via linear interpolation."""
    idx = [k for k in range(len(x)) if x[k] >= lo]
    if not idx:
        raise ValueError(f"No points found with x >= {lo}.")
    k = max(idx, key=lambda m: y[m])
    pp = y[k]
    half = pp / 2.0
    i = k
    while i > 0 and y[i - 1] > half:
        i -= 1
    j = k
    while j < len(x) - 1 and y[j + 1] > half:
        j += 1
    if i > 0 and (y[i] - y[i - 1]) != 0:
        e1 = x[i - 1] + (half - y[i - 1]) * (x[i] - x[i - 1]) / (y[i] - y[i - 1])
    else:
        e1 = x[i]
    if j < len(x) - 1 and (y[j] - y[j + 1]) != 0:
        e2 = x[j] + (y[j] - half) * (x[j + 1] - x[j]) / (y[j] - y[j + 1])
    else:
        e2 = x[j]
    fw = e2 - e1
    return dict(
        PP=pp, Emax=x[k], E1=e1, E2=e2, FWHM=fw,
        R=(100.0 * fw / x[k]) if x[k] else 0.0,
        area=1.064 * pp * fw, sigma=fw / 2.355,
    )


_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫−", "0123456789.-")


def _try_float(v: Any) -> Optional[float]:
    if v is None:
        return None
    s = str(v).strip().translate(_DIGITS)
    if re.fullmatch(r"-?[1-9]\d{0,2}(,\d{3})+(\.\d+)?", s):             # 1,111 is a thousand and more; 0,111 and 1,11 are not
        s = s.replace(",", "")
    elif re.fullmatch(r"-?\d+,\d+", s):
        s = s.replace(",", ".")
    try:
        f = float(s)
    except ValueError:
        return None
    return f if math.isfinite(f) else None


def table_shape(rows: List[List[str]]) -> Dict[str, Any]:
    """Where the readings of a table are: x (its column, from 0: the first that holds numbers), header, data (the lines under it),
    left (how many of them give no point), words [(column from 1, its first words)] passed over."""
    wide = max((len(r) for r in rows), default=0)
    cell = lambda r, c: _try_float(r[c]) if c < len(r) else None
    count = [sum(cell(r, c) is not None for r in rows) for c in range(wide)]
    x = next((c for c in range(wide) if count[c] >= 2), next((c for c in range(wide) if count[c]), 0))
    header = len(rows) >= 2 and cell(rows[0], x) is None and any(str(c).strip() and _try_float(c) is None for c in rows[0])
    data = rows[1:] if header else rows
    left = sum(1 for r in data if cell(r, x) is None or not any(cell(r, c) is not None for c in range(x + 1, wide)))
    words = [(c + 1, next(str(r[c]).strip() for r in rows if c < len(r) and str(r[c]).strip())) for c in range(wide)
             if not count[c] and any(c < len(r) and str(r[c]).strip() for r in rows)]
    return {"x": x, "header": header, "data": data, "left": left, "words": words}


def rows_to_figure_spec(
    rows: List[List[str]],
    xlabel: str = "",
    ylabel: str = "",
    title: str = "",
    width_mm: float = 168.0,
    height_mm: float = 70.0,
    dpi: int = 300,
    kind: str = "points",
    marker: str = "o",
    open_marker: bool = True,
    marker_size: float = 4.5,
    line_width: float = 1.3,
    palette: str = "matlab",
    grid: bool = True,
    font_size: float = 9.5,
    legend: str = "best",
    xlog: bool = False,
    ylog: bool = False,
    fit_kind: str = "none",
    peak_from: Optional[float] = None,
) -> Dict[str, Any]:
    """Build a complete mode='figure' specification from table rows (header optional)."""
    if not rows:
        raise ValueError("Table has no rows.")
    shape = table_shape(rows)
    data, x_col = shape["data"], shape["x"]
    if shape["header"]:
        head = [str(c).strip() or f"Col {i+1}" for i, c in enumerate(rows[0])]
    else:
        max_c = max(len(r) for r in rows)
        head = ["x" if i == x_col else f"y{i - x_col}" for i in range(max_c)]

    xs = [_try_float(r[x_col]) if x_col < len(r) else None for r in data]
    series: List[Dict[str, Any]] = []
    for j in range(x_col + 1, len(head)):
        pts = [(x, _try_float(r[j])) for x, r in zip(xs, data) if x is not None and j < len(r) and _try_float(r[j]) is not None]
        if not pts:
            continue
        s: Dict[str, Any] = {
            "x": [p[0] for p in pts],
            "y": [p[1] for p in pts],
            "kind": kind,
            "marker": marker,
            "open": bool(open_marker),
            "size": float(marker_size),
            "width": float(line_width),
            "color": len(series),
            "label": head[j] or f"Series {j}",
        }
        if peak_from is not None:
            s["peak"] = {"from": float(peak_from), "bar": True}
            s["label"] = f"{s['label']}: FWHM = {{FWHM:.3f}}"
        series.append(s)

    if not series:
        raise ValueError("No numeric Y columns found in data.")

    leg_val: Any = False if str(legend).lower() in ("none", "false", "off", "") else legend
    panel: Dict[str, Any] = {
        "series": series,
        "xlabel": xlabel or head[x_col],
        "ylabel": ylabel or (head[1] if len(head) == 2 else ""),
        "xlog": bool(xlog),
        "ylog": bool(ylog),
        "legend": leg_val,
    }
    if title.strip():
        panel["title"] = title.strip()
    if fit_kind in ("linear", "exp_inv"):
        lbl = (
            "fit: slope = {slope:.4g}, R$^2$ = {r2:.4f}"
            if fit_kind == "linear"
            else "exp fit: B = {B:.4g}, R$^2$ = {r2:.4f}"
        )
        panel["fits"] = [{
            "x": series[0]["x"],
            "y": series[0]["y"],
            "kind": fit_kind,
            "color": 1 if len(series) == 1 else 3,
            "width": max(1.0, float(line_width)),
            "label": lbl,
        }]
    return {
        "mode": "figure",
        "width_mm": float(width_mm),
        "height_mm": float(height_mm),
        "dpi": int(dpi),
        "palette": palette if palette in PALETTES else "matlab",
        "rc": {"axes.grid": bool(grid), "font.size": float(font_size)},
        "panels": [panel],
    }


def csv_to_figure_spec(
    path: str | Path,
    xlabel: str = "",
    ylabel: str = "",
    width_mm: float = 168.0,
    height_mm: float = 70.0,
    xlog: bool = False,
    ylog: bool = False,
    fit_kind: str = "none",
    peak_from: Optional[float] = None,
    **kwargs: Any,
) -> Dict[str, Any]:
    """Backwards-compatible wrapper accepting CSV, TSV, or Excel .xlsx paths."""
    rows = read_table_rows(path)
    return rows_to_figure_spec(
        rows,
        xlabel=xlabel,
        ylabel=ylabel,
        width_mm=width_mm,
        height_mm=height_mm,
        xlog=xlog,
        ylog=ylog,
        fit_kind=fit_kind,
        peak_from=peak_from,
        **kwargs,
    )


def format_figure_results(res: List[Dict[str, Any]], lang: str = "ar") -> str:
    """Format computed fit/peak/histogram numbers cleanly in Arabic or English."""
    en = str(lang).lower().startswith("en")
    out: List[str] = []
    for p in res or []:
        for f in p.get("fits", []):
            if "slope" in f:
                out.append(
                    f"• Linear fit: slope = {f['slope']:.6g}, intercept = {f['intercept']:.6g}, R² = {f['r2']:.4f}"
                    if en
                    else f"• خط المطابقة: الميل = \u2066{f['slope']:.6g}\u2069، المقطع = \u2066{f['intercept']:.6g}\u2069، \u2066R² = {f['r2']:.4f}\u2069"
                )
            else:
                out.append(
                    f"• Exp fit: B = {f['B']:.6g}, A = {f['A']:.6g}, R² = {f['r2']:.4f}"
                    if en
                    else f"• مطابقة أسية: \u2066B = {f['B']:.6g}\u2069، \u2066A = {f['A']:.6g}\u2069، \u2066R² = {f['r2']:.4f}\u2069"
                )
        for k in p.get("peaks", []):
            nm = k.get("label", "").split(":")[0]
            out.append(
                f"• Peak ({nm}): P.P = {k['PP']:g}, E max = {k['Emax']:g}, FWHM = {k['FWHM']:.3f}, R = {k['R']:.1f} %"
                if en
                else f"• القمة ({nm}): \u2066P.P = {k['PP']:g}\u2069، \u2066E max = {k['Emax']:g}\u2069، \u2066FWHM = {k['FWHM']:.3f}\u2069، \u2066R = {k['R']:.1f} %\u2069"
            )
        for h in p.get("hists", []):
            out.append(
                f"• Distribution: x̄ = {h['mean']:.1f}, σ = {h['sigma']:.2f}, FSD = {h['fsd']:.2f} %"
                if en
                else f"• التوزيع: \u2066x̄ = {h['mean']:.1f}\u2069، \u2066σ = {h['sigma']:.2f}\u2069، \u2066FSD = {h['fsd']:.2f} %\u2069"
            )
    return "\n".join(out)


# ------------------------------------------------------------------ drawing
def _series(ax, s: Dict[str, Any], P: Dict[str, Any], res: Dict[str, Any]) -> None:
    x = list(s["x"])
    y = [float("nan") if (P.get("ylog") and v is not None and v <= 0) else v for v in s["y"]]
    c = col(s.get("color"), 0)
    kind = s.get("kind", "line+points")
    r: Dict[str, Any] = {}
    if s.get("peak"):
        r = peak_fwhm(x, list(s["y"]), float(s["peak"].get("from", min(x))))
        res.setdefault("peaks", []).append(dict(label=s.get("label", ""), **r))
    lab = sanitize_mathtext(fill(s.get("label"), r))
    mk = s.get("marker", "o")
    is_open = bool(s.get("open", True))
    mfc = "white" if (is_open and mk not in ("+", "x", "1", "2", "3", "4")) else c
    lw = s.get("width", 1.3 if kind != "line+points" or len(x) < 25 else 1.0)
    ms = s.get("size", 4.2)
    if kind == "bars":
        ax.bar(x, y, width=s.get("bar_width", 0.8), align=s.get("align", "center"), color=c, alpha=s.get("alpha", 0.28),
               edgecolor=c, linewidth=0.9, label=lab)
    elif kind == "sticks":
        ax.vlines(x, 0, y, color=c, lw=s.get("width", 2.2), label=lab)
        for xi, yi, t in zip(x, y, s.get("tops", [])):
            ax.text(xi, yi + s.get("top_gap", 3), sanitize_mathtext(str(t)), ha="center", va="bottom", fontsize=s.get("top_size", 8))
    elif kind == "points":
        ax.plot(x, y, linestyle="None", marker=mk, color=c, mfc=mfc, mec=c, mew=max(0.9, lw * 0.8) if "width" in s else 1.0, ms=ms, label=lab)
    else:
        ls = s.get("dash", "-")
        mm = "" if kind == "line" else mk
        ax.plot(x, y, linestyle=ls, marker=mm, color=c, mfc=mfc, mec=c, lw=lw, ms=ms, label=lab)
    if s.get("peak", {}).get("bar", False) and r:
        ax.plot([r["E1"], r["E2"]], [r["PP"] / 2.0] * 2, color=c, lw=2.2, alpha=0.7)


def _hist(ax, h: Dict[str, Any], res: Dict[str, Any]) -> None:
    st = interval_stats(h["values"], h.get("k", 5))
    res.setdefault("hists", []).append({k: v for k, v in st.items()})
    c = col(h.get("color"), 0)
    draw = h.get("draw", "bars")
    lab = sanitize_mathtext(fill(h.get("label"), st))
    edge = 0.5 if all(float(x).is_integer() for x in h["values"]) else 0.0     # a bar of counts 10 to 14 stands from 9.5 to 14.5
    if draw == "bars":
        hgt = [f / st["n"] for f in st["F"]] if h.get("frac") else st["F"]
        ax.bar([a - edge for a, _b in st["iv"]], hgt, width=st["w"], align="edge", color=c, alpha=0.28, edgecolor=c, linewidth=0.9, label=lab)
    elif draw == "points":
        hgt = [f / st["n"] for f in st["F"]] if h.get("frac") else st["F"]
        ax.plot([a - edge + st["w"] / 2.0 for a, _b in st["iv"]], hgt, "o-", color=c, mfc="white", label=lab)
    elif draw == "wn":
        ax.plot(st["X"], st["Wn"], "o-", color=c, mfc="white", label=lab)
    g = h.get("gaussian")
    if g and st["sigma"] > 0:
        _, np = _load_mpl()
        xs = np.linspace(st["mean"] - 4 * st["sigma"], st["mean"] + 4 * st["sigma"], 401)
        ys = np.exp(-((xs - st["mean"]) ** 2) / (2 * st["sigma"] ** 2)) / (st["sigma"] * math.sqrt(2 * math.pi))
        if draw != "wn":                                              # the density itself; over bars it has their height
            ys = ys * st["w"] * (1 if h.get("frac") else st["n"])
        ax.plot(xs, ys, color=col(g.get("color"), 1), label=sanitize_mathtext(fill(g.get("label"), st)))
    if h.get("mean_line"):
        ax.axvline(st["mean"], color="#555555", ls="--", lw=0.8)
        yl = ax.get_ylim()
        ax.text(st["mean"] + h.get("mean_dx", 4), yl[0] + 0.04 * (yl[1] - yl[0]), sanitize_mathtext(fill(h["mean_line"], st)), fontsize=8.5, rotation=90, va="bottom")


def _gaussian(ax, g: Dict[str, Any], res: Dict[str, Any]) -> None:
    st = interval_stats(g["values"], g.get("k", 5))
    res.setdefault("gaussians", []).append({k: v for k, v in st.items() if k in ("mean", "sigma", "fsd", "n", "w")})
    if st["sigma"] <= 0:
        return
    _, np = _load_mpl()
    xs = np.linspace(st["mean"] - 4 * st["sigma"], st["mean"] + 4 * st["sigma"], 401)
    ys = np.exp(-((xs - st["mean"]) ** 2) / (2 * st["sigma"] ** 2)) / (st["sigma"] * math.sqrt(2 * math.pi))
    ax.plot(xs, ys, color=col(g.get("color"), 0), label=sanitize_mathtext(fill(g.get("label"), st)))


def _fit(ax, f: Dict[str, Any], res: Dict[str, Any]) -> None:
    x, y = list(f["x"]), list(f["y"])
    use = f.get("use") or [True] * len(x)
    xs = [a for a, u in zip(x, use) if u]
    ys = [b for b, u in zip(y, use) if u]
    kind = f.get("kind", "linear")
    r = linear_fit(xs, ys) if kind == "linear" else exp_inv_fit(xs, ys)
    res.setdefault("fits", []).append(dict(kind=kind, **r))
    x1, x2 = f.get("range", [min(xs), max(xs)])
    _, np = _load_mpl()
    t = np.linspace(x1, x2, 200)
    yy = r["slope"] * t + r["intercept"] if kind == "linear" else r["A"] * np.exp(r["B"] / t)
    ax.plot(t, yy, color=col(f.get("color"), 1), ls=f.get("dash", "-"), lw=f.get("width", 1.1), label=sanitize_mathtext(fill(f.get("label"), r)))


def _flat(res: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k in ("fits", "peaks", "hists"):
        if res.get(k):
            out.update({kk: vv for kk, vv in res[k][0].items() if not isinstance(vv, list)})
    return out


def _panel(ax, P: Dict[str, Any]) -> Dict[str, Any]:
    res: Dict[str, Any] = {}
    if P.get("xlog"):
        ax.set_xscale("log")
    if P.get("ylog"):
        ax.set_yscale("log")
    for s in P.get("spans", []):
        ax.axvspan(s["x1"], s["x2"], color=col(s.get("color"), 4), alpha=s.get("alpha", 0.1), lw=0)
        if s.get("text"):
            ax.text((s["x1"] + s["x2"]) / 2.0, s.get("ty", 0), sanitize_mathtext(s["text"]), ha="center", fontsize=s.get("size", 9),
                    style="italic" if s.get("italic", True) else "normal", color=s.get("text_color", "#2e6b1f"))
    for h in P.get("hist", []):
        _hist(ax, h, res)
    for g in P.get("gaussian", []):
        _gaussian(ax, g, res)
    for s in P.get("series", []):
        _series(ax, s, P, res)
    for f in P.get("fits", []):
        _fit(ax, f, res)
    for h in P.get("hlines", []):
        ax.axhline(h["y"], color=h.get("color", "#555555"), ls=h.get("dash", "-"), lw=h.get("width", 0.7))
    for key in ("xlim", "ylim"):
        if P.get(key):
            getattr(ax, "set_" + key)(*P[key])
    for v in P.get("vlines", []):
        ax.axvline(v["x"], color=v.get("color", "#555555"), ls=v.get("dash", "--"), lw=v.get("width", 0.8))
        if v.get("text"):
            ax.text(v["x"] + v.get("dx", 3), v.get("ty", 0), sanitize_mathtext(v["text"]), fontsize=v.get("size", 8.5), rotation=v.get("rot", 90), va="bottom")
    for t in P.get("texts", []):
        kw = dict(
            ha=t.get("ha", "left"), va=t.get("va", "bottom"), fontsize=t.get("size", 8.5),
            color=col(t.get("color"), 0) if isinstance(t.get("color"), int) else t.get("color", "#222222"),
            rotation=t.get("rot", 0), style="italic" if t.get("italic") else "normal",
            fontweight="bold" if t.get("bold") else "normal",
        )
        if t.get("axes"):
            kw["transform"] = ax.transAxes
        ax.text(t["x"], t["y"], sanitize_mathtext(fill(t["text"], _flat(res))), **kw)
    for a in P.get("annotate", []):
        ax.annotate(sanitize_mathtext(a["text"]), tuple(a["xy"]), textcoords="offset points", xytext=tuple(a.get("offset", [5, -3])),
                    fontsize=a.get("size", 7.6), color=col(a.get("color"), 1))
    for a in P.get("arrows", []):
        ax.annotate("", xy=tuple(a["to"]), xytext=tuple(a["from"]), arrowprops=dict(arrowstyle="<->" if a.get("both", True) else "->", lw=0.8))
    if P.get("top_axis"):
        _, np = _load_mpl()
        T = P["top_axis"]
        c = T["c"]
        sec = ax.secondary_xaxis("top", functions=(lambda x: c / np.maximum(x, 1e-9), lambda e: c / np.maximum(e, 1e-9)))
        sec.set_xlabel(sanitize_mathtext(T.get("label", "")), fontsize=T.get("size", 8.5))
        if T.get("ticks"):
            sec.set_ticks(T["ticks"])
    for key in ("xticks", "yticks"):
        if P.get(key):
            getattr(ax, "set_" + key)(P[key])
    if P.get("title"):
        ax.set_title(sanitize_mathtext(P["title"]), fontsize=10.5, pad=6)
    if P.get("xlabel"):
        ax.set_xlabel(sanitize_mathtext(P["xlabel"]))
    if P.get("ylabel"):
        ax.set_ylabel(sanitize_mathtext(P["ylabel"]))
    if P.get("legend", "best"):
        handles, labels = ax.get_legend_handles_labels()
        if any(labels):
            ax.legend(loc=P.get("legend", "best"), fontsize=P.get("legend_size", 8.5))
    if P.get("label"):
        ax.text(0.015, 0.975, P["label"], transform=ax.transAxes, va="top", ha="left", fontsize=10, fontweight="bold")
    return res


def _build_mpl_figure(spec: Dict[str, Any]):
    global _ACTIVE_PALETTE
    plt, np = _load_mpl()
    pal_name = str(spec.get("palette", "matlab")).lower()
    _ACTIVE_PALETTE = PALETTES.get(pal_name, MATLAB)
    P = spec["panels"]
    W = spec.get("width_mm", 168) / 25.4
    H = spec.get("height_mm", 70) / 25.4
    fig, axs = plt.subplots(1, len(P), figsize=(W, H), gridspec_kw=dict(width_ratios=spec.get("widths", [1] * len(P))))
    axs = np.atleast_1d(axs)
    results = [_panel(ax, p) for ax, p in zip(axs, P)]
    fig.tight_layout(pad=0.4, w_pad=1.6)
    for _ in range(2):                                                # the new size may bring wider numbers (4.5 for 4), which push the title of the axis off the sheet
        seen = fig.get_tightbbox(fig.canvas.get_renderer())
        if seen.x0 > -0.01 and seen.y0 > -0.01 and seen.x1 < W + 0.01 and seen.y1 < H + 0.01:
            break
        fig.tight_layout(pad=0.4, w_pad=1.6)
    return fig, results


def render_png_bytes(spec: Dict[str, Any], dpi: Optional[int] = None) -> Tuple[bytes, List[Dict[str, Any]]]:
    """Render a mode='figure' spec to PNG bytes in memory for instant live preview updates."""
    plt, _ = _load_mpl()
    with plt.rc_context({**RC, **spec.get("rc", {})}):
        fig, results = _build_mpl_figure(spec)
        buf = io.BytesIO()
        try:
            fig.savefig(buf, format="png", dpi=int(dpi or spec.get("dpi", 180)), facecolor="white")
        finally:
            plt.close(fig)
        return buf.getvalue(), results


def figure(spec: Dict[str, Any], base: str) -> Tuple[List[str], List[Dict[str, Any]]]:
    """Render spec into base.png / base.pdf (and base - results.json). Returns (files, results)."""
    plt, _ = _load_mpl()
    with plt.rc_context({**RC, **spec.get("rc", {})}):
        fig, results = _build_mpl_figure(spec)
        os.makedirs(os.path.dirname(os.path.abspath(base)), exist_ok=True)
        files: List[str] = []
        try:
            for f in spec.get("formats", ["png", "pdf"]):
                out_f = f"{base}.{f}"
                fig.savefig(out_f, dpi=int(spec.get("dpi", 300)), facecolor="white")
                files.append(out_f)
        finally:
            plt.close(fig)
    if any(results):
        rj = f"{base} - results.json"
        tmp = f"{rj}.tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(results, fh, ensure_ascii=False, indent=1, default=float)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        os.replace(tmp, rj)
        files.append(rj)
    return files, results
