"""What stands between the readings and the sheet: the photopeak and the straight line with their steps as a lab report shows them, the
MATLAB curve, a comfortable scale, a place for the white box, and the readings from Excel, CSV or the clipboard.

No window here and no matplotlib: it makes the JSON that graph_on_paper.py draws.
"""
from __future__ import annotations

import copy
import csv
import importlib.util
import io
import json
import math
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

TOOL_DIR = Path(__file__).resolve().parent
EXAMPLES_DIR = TOOL_DIR / "examples"
READINGS = EXAMPLES_DIR / "source" / "e67_data.py"                  # readings of two nuclear laboratory experiments
SAMPLE = EXAMPLES_DIR / "sample_test_line.json"

RED_GUIDE = "#D62728"
GREEN_GUIDE = "#1E9E2F"
MATLAB_BLUE = "#0072BD"
MATLAB_MARKER = "#A2142F"

NICE_STEPS = (1.0, 2.0, 2.5, 5.0)
SERIES = (("#0072BD", "o"), ("#D95319", "s"), ("#2E8B3D", "^"), ("#7E2F8E", "D"))      # several series on one sheet: the colour and the mark of each


# ---------------------------------------------------------------------------
# 1. Exact Interpolation & MATLAB Bell-Head Curve Mechanics (from e67_print.py)
# ---------------------------------------------------------------------------

def pchip(x: Sequence[float], y: Sequence[float], xs: Sequence[float]) -> List[float]:
    """Shape-preserving piecewise cubic Hermite interpolation (Fritsch-Carlson, MATLAB pchip)."""
    n = len(x)
    if n == 0:
        return []
    if n == 1:
        return [float(y[0]) for _ in xs]
    if n == 2:
        dx = x[1] - x[0] or 1e-12
        slope = (y[1] - y[0]) / dx
        return [y[0] + slope * (t - x[0]) for t in xs]

    h = [x[i + 1] - x[i] for i in range(n - 1)]
    d = [(y[i + 1] - y[i]) / (h[i] if h[i] != 0 else 1e-12) for i in range(n - 1)]
    m = [0.0] * n
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, n - 1):
        if d[i - 1] * d[i] > 0:
            w1 = 2 * h[i] + h[i - 1]
            w2 = h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])

    out: List[float] = []
    for t in xs:
        i = min(max(0, next((k for k in range(n - 1) if t <= x[k + 1]), n - 2)), n - 2)
        hi = h[i] if h[i] != 0 else 1e-12
        s = (t - x[i]) / hi
        h00 = 2 * s**3 - 3 * s**2 + 1
        h10 = s**3 - 2 * s**2 + s
        h01 = -2 * s**3 + 3 * s**2
        h11 = s**3 - s**2
        out.append(h00 * y[i] + h10 * hi * m[i] + h01 * y[i + 1] + h11 * hi * m[i + 1])
    return out


def bell_peak_params(xs: Sequence[float], ys: Sequence[float], k: int) -> Optional[Tuple[float, float, float]]:
    """Gaussian photo peak through the three highest readings (k-1, k, k+1): MATLAB bell head."""
    if k <= 0 or k >= len(xs) - 1:
        return None
    c_prev, c_mid, c_next = ys[k - 1], ys[k], ys[k + 1]
    if c_prev <= 0 or c_mid <= 0 or c_next <= 0:
        return None
    l1, l2, l3 = math.log(c_prev), math.log(c_mid), math.log(c_next)
    h1, h2 = xs[k] - xs[k - 1], xs[k + 1] - xs[k]
    if h1 <= 0 or h2 <= 0:
        return None
    left, right = (l2 - l1) / h1, (l3 - l2) / h2
    bend = (right - left) / (h1 + h2)                                 # ln y = l2 + tilt (x - xk) + bend (x - xk)^2, whatever parts the readings
    if bend * h1 * h2 >= -5e-13:
        return None
    tilt = right - bend * h2
    mu = xs[k] - tilt / (2 * bend)
    s2 = -1 / (2 * bend)
    amp = math.exp(l2 + (mu - xs[k]) ** 2 / (2 * s2))
    return mu, math.sqrt(s2), amp


def curve_for_matlab(
    xs: Sequence[float],
    ys: Sequence[float],
    peak_k: Optional[int] = None,
    samples: int = 1200,
) -> Tuple[List[List[float]], Optional[Dict[str, float]]]:
    """Smooth MATLAB curve = Gaussian photo peak + PCHIP of residuals (passes through every reading)."""
    if len(xs) < 2:
        return [[float(a), float(b)] for a, b in zip(xs, ys)], None

    grid_x = [xs[0] + i * (xs[-1] - xs[0]) / samples for i in range(samples + 1)]
    bell = bell_peak_params(xs, ys, peak_k) if peak_k is not None else None

    if bell is not None:
        mu, sigma, amp = bell
        g = lambda xv: amp * math.exp(-((xv - mu) ** 2) / (2 * sigma * sigma))
        res = [ci - g(li) for li, ci in zip(xs, ys)]
        grid_y = [max(0.0, g(xv) + ev) for xv, ev in zip(grid_x, pchip(xs, res, grid_x))]
        meta = {"mu": round(mu, 4), "sigma": round(sigma, 4), "A": round(amp, 1)}
    else:
        grid_y = pchip(xs, ys, grid_x)
        meta = None

    return [[round(xv, 5), round(yv, 3)] for xv, yv in zip(grid_x, grid_y)], meta


# ---------------------------------------------------------------------------
# 2. Modular Analysis Registry (Easy to Extend: 1 Function per Analysis Type)
# ---------------------------------------------------------------------------

def _unit_from_label(label: str, fallback: str) -> str:
    m = re.search(r"\(([^)]+)\)", label or "")
    return m.group(1).strip() if m else fallback


def _name_from_label(label: str) -> str:
    """«L.L» of «L.L (volt)»."""
    return re.sub(r"\s*\([^)]*\)\s*", " ", label or "").strip()


def analyse_photo_peak(xs: Sequence[float], ys: Sequence[float], x_min: float = 0.0, xlabel: str = "L.L (volt)", ylabel: str = "C/R",
                       background: Optional[Sequence[float]] = None, **_kw) -> Dict[str, Any]:
    """The nuclear laboratory's photopeak, as e67_data.analyse() has it to the letter. The unit and the names are the axes' own.
    background: two x, one on each side of the peak; what lies under the straight line between them is taken away first."""
    if background:
        return _above_background(xs, ys, background, x_min, xlabel, ylabel)
    if len(xs) < 3 or len(xs) != len(ys):
        return {"ok": False, "type": "photo_peak", "why": "few", "error": "a photopeak needs at least 3 readings."}

    idx = [m for m in range(len(xs)) if xs[m] >= x_min - 1e-12]
    if not idx:
        idx = list(range(len(xs)))
    k = max(idx, key=lambda m: ys[m])
    pp = ys[k]
    half = pp / 2.0

    i = k
    while i > 0 and ys[i - 1] > half:
        i -= 1
    j = k
    while j < len(xs) - 1 and ys[j + 1] > half:
        j += 1

    if i == 0 or j >= len(xs) - 1 or ys[i] == ys[i - 1] or ys[j] == ys[j + 1]:
        return {
            "ok": False,
            "type": "photo_peak",
            "k": k,
            "PP": pp,
            "Emax": xs[k],
            "half": half,
            "why": "half",
            "error": "the readings do not fall to P.P/2 on both sides of the peak: look for it from another x, or take more readings beside it.",
        }

    e1_raw = xs[i - 1] + (half - ys[i - 1]) * (xs[i] - xs[i - 1]) / (ys[i] - ys[i - 1])
    e2_raw = xs[j] + (ys[j] - half) * (xs[j + 1] - xs[j]) / (ys[j] - ys[j + 1])
    dec = max(0, 1 - math.floor(math.log10(min(xs[i] - xs[i - 1], xs[j + 1] - xs[j])) + 1e-9))      # to a tenth of what parts two readings: 2 decimals for 0.1
    _fmt2 = lambda v: f"{v:.{dec}f}"
    u = _unit_from_label(xlabel, "")
    u = " " + u if u else ""
    xn, yn = _name_from_label(xlabel) or "x", _name_from_label(ylabel) or "y"
    e1 = round(e1_raw + 1e-9, dec)
    e2 = round(e2_raw + 1e-9, dec)
    fwhm = round(e2 - e1, dec)

    emax = xs[k]
    res_pct = (fwhm / emax * 100.0) if emax else 0.0
    area = 1.064 * pp * fwhm
    sigma = fwhm / 2.36 if fwhm > 0 else 0.0
    wmax = (1.0 / (sigma * math.sqrt(2.0 * math.pi))) if sigma > 0 else 0.0

    dx1 = xs[i] - xs[i - 1]
    dx2 = xs[j + 1] - xs[j]
    pp_s = f"{pp:.10g}"
    half_s = f"{half:.10g}"
    steps = [
        f"P.P = A max = {yn} max = {pp_s}   (at {xn} = {emax:.10g}{u})",
        f"E max = {emax:.10g}{u}",
        f"P.P / 2 = {pp_s} / 2 = {half_s}",
        f"E1 = {xs[i - 1]:.10g} + ({half_s} − {ys[i - 1]:.10g}) / ({ys[i]:.10g} − {ys[i - 1]:.10g}) × {dx1:.10g} = {_fmt2(e1)}{u}",
        f"E2 = {xs[j]:.10g} + ({ys[j]:.10g} − {half_s}) / ({ys[j]:.10g} − {ys[j + 1]:.10g}) × {dx2:.10g} = {_fmt2(e2)}{u}",
        f"FWHM = ΔE = E2 − E1 = {_fmt2(e2)} − {_fmt2(e1)} = {_fmt2(fwhm)}{u}",
        f"R = (ΔE / E max) × 100 % = ({_fmt2(fwhm)} / {emax:.10g}) × 100 % = {res_pct:.1f} %",
        f"Area = 1.064 × A max × FWHM = 1.064 × {pp_s} × {_fmt2(fwhm)} = {area:.1f}",
        f"σ = FWHM / 2.36 = {_fmt2(fwhm)} / 2.36 = {sigma:.3f}{u}",
        f"W max = 1 / (σ √(2π)) = 1 / ({sigma:.3f} × 2.507) = {wmax:.2f}{u + '⁻¹' if u else ''}",
    ]

    box_results = [
        f"P.P = A max = {pp_s}",
        f"P.P / 2 = {half_s}",
        f"E max = {emax:.10g}{u}",
        f"E1 = {_fmt2(e1)}{u}",
        f"E2 = {_fmt2(e2)}{u}",
        f"FWHM = E2 − E1 = {_fmt2(fwhm)}{u}",
    ]

    return {
        "ok": True,
        "type": "photo_peak",
        "PP": pp,
        "Emax": emax,
        "half": half,
        "E1": e1,
        "E2": e2,
        "FWHM": fwhm,
        "dec": dec,
        "R": res_pct,
        "Area": area,
        "sigma": sigma,
        "Wmax": wmax,
        "i": i,
        "j": j,
        "k": k,
        "a1": (xs[i - 1], ys[i - 1], xs[i], ys[i]),
        "a2": (xs[j], ys[j], xs[j + 1], ys[j + 1]),
        "steps_text": "\n".join(steps),
        "box_results": box_results,
    }


def _above_background(xs: Sequence[float], ys: Sequence[float], background: Sequence[float], x_min: float, xlabel: str, ylabel: str) -> Dict[str, Any]:
    """The photopeak of the net counts: each reading less the height of a straight line, B, drawn from the reading nearest to the
    first x to the one nearest to the second."""
    a, b = sorted(min(range(len(xs)), key=lambda m: abs(xs[m] - v)) for v in background)
    if b - a < 4:
        return {"ok": False, "type": "photo_peak", "why": "background", "error": "the background needs one x on each side of the peak, with at least 3 readings between them."}
    slope = (ys[b] - ys[a]) / (xs[b] - xs[a])
    line = lambda x: ys[a] + slope * (x - xs[a])
    net = [ys[m] - line(xs[m]) for m in range(a, b + 1)]
    top = max(net)
    if top <= 0:
        return {"ok": False, "type": "photo_peak", "why": "background", "error": f"nothing rises above the background between x = {xs[a]:g} and {xs[b]:g}."}
    digits = max(0, 3 - math.floor(math.log10(top)))                                              # four figures: 733.8, not 733.8333333
    r = analyse_photo_peak(xs[a:b + 1], [round(v, digits) for v in net], x_min, xlabel, f"{_name_from_label(ylabel) or 'y'} − B")
    if not r["ok"]:
        return r
    x_name, sign = _name_from_label(xlabel) or "x", "+" if slope >= 0 else "−"
    r.update(k=r["k"] + a, i=r["i"] + a, j=r["j"] + a, background=[xs[a], ys[a], xs[b], ys[b]], slope=slope)
    r["steps_text"] = f"Background: B = {ys[a]:.10g} {sign} {abs(slope):.4g} × ({x_name} − {xs[a]:.10g}), the line from ({xs[a]:.10g}, {ys[a]:.10g}) to ({xs[b]:.10g}, {ys[b]:.10g})\n" + r["steps_text"]
    r["box_results"] = ["Background subtracted", *r["box_results"]]
    return r


def background_at(analysis: Dict[str, Any], x: float) -> float:
    """How high the background line is at x; 0 when none was taken away."""
    if not analysis.get("background"):
        return 0.0
    return analysis["background"][1] + analysis["slope"] * (x - analysis["background"][0])


def peak_can_start(xs: Sequence[float], ys: Sequence[float]) -> Optional[float]:
    """The first x from which a photopeak can be measured, to suggest when the highest reading is not one (noise at the start)."""
    xs, ys = in_order(xs, ys)
    return next((x for x in xs if analyse_photo_peak(xs, ys, x_min=x)["ok"]), None)


def analyse_linear_fit(xs: Sequence[float], ys: Sequence[float], **_kw) -> Dict[str, Any]:
    """Ordinary least-squares straight-line fit: y = m·x + b with R² and standard errors."""
    n = len(xs)
    if n < 2 or n != len(ys):
        return {"ok": False, "type": "linear_fit", "why": "two", "error": "a least-squares line needs at least two readings."}

    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 1e-18:
        return {"ok": False, "type": "linear_fit", "why": "same", "error": "every x is the same: there is no slope."}
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx
    intercept = my - slope * mx

    ss_tot = sum((y - my) ** 2 for y in ys)
    ss_res = sum((y - (slope * x + intercept)) ** 2 for x, y in zip(xs, ys))
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 1e-18 else 1.0

    se_slope = math.sqrt((ss_res / (n - 2)) / sxx) if n > 2 and ss_res >= 0 else 0.0
    se_int = se_slope * math.sqrt(sum(x * x for x in xs) / n) if n > 2 else 0.0

    sign = "+" if intercept >= 0 else "−"
    steps = [
        f"n = {n},   x̄ = {mx:.4g},   ȳ = {my:.4g}",
        f"Slope (m) = Σ(x − x̄)(y − ȳ) / Σ(x − x̄)² = {slope:.5g} ± {se_slope:.3g}",
        f"Intercept (b) = ȳ − m·x̄ = {intercept:.5g} ± {se_int:.3g}",
        f"Equation: y = {slope:.5g} x {sign} {abs(intercept):.5g}",
        f"R² = {r2:.5f}",
    ]
    box_results = [
        f"Slope m = {slope:.4g}",
        f"Intercept b = {intercept:.4g}",
        f"R² = {r2:.4f}",
    ]
    return {
        "ok": True,
        "type": "linear_fit",
        "slope": slope,
        "intercept": intercept,
        "se_slope": se_slope,
        "se_intercept": se_int,
        "r2": r2,
        "steps_text": "\n".join(steps),
        "box_results": box_results,
    }


def analyse_none(xs: Sequence[float], ys: Sequence[float], **_kw) -> Dict[str, Any]:
    """No analytical fit — raw data readings & curve only."""
    return {
        "ok": True,
        "type": "none",
        "steps_text": f"no analysis; readings: {len(xs)}",
        "box_results": [],
    }


ANALYSIS_REGISTRY: Dict[str, Tuple[str, Callable[..., Dict[str, Any]]]] = {
    "photo_peak": ("Spectrum with a photopeak (P.P, E1, E2, FWHM, R)", analyse_photo_peak),
    "linear_fit": ("Least-squares line (slope, intercept, R²)", analyse_linear_fit),
    "none": ("No analysis (points and curve only)", analyse_none),
}


def run_analysis(kind: str, xs: Sequence[float], ys: Sequence[float], x_min: float = 0.0, xlabel: str = "L.L (volt)", ylabel: str = "C/R", background: Optional[Sequence[float]] = None) -> Dict[str, Any]:
    _, fn = ANALYSIS_REGISTRY.get(kind, ANALYSIS_REGISTRY["none"])
    return fn(xs, ys, x_min=x_min, xlabel=xlabel, ylabel=ylabel, background=background)


def in_order(xs: Sequence[float], ys: Sequence[float]) -> Tuple[List[float], List[float]]:
    """The readings from the smallest x up, those of one x as their mean: a curve and a peak need that, however they were written."""
    if all(a < b for a, b in zip(xs, xs[1:])):
        return list(xs), list(ys)
    at: Dict[float, List[float]] = {}
    for x, y in zip(xs, ys):
        at.setdefault(x, []).append(y)
    return sorted(at), [sum(at[x]) / len(at[x]) for x in sorted(at)]


# ---------------------------------------------------------------------------
# 3. Auto-Scale, Orientation Suggestion & Zero-Overlap White Info Box
# ---------------------------------------------------------------------------

def _pick_nice_step(raw_step: float) -> float:
    """Pick smallest human-friendly step in {1, 2, 2.5, 5} × 10^n >= raw_step."""
    if raw_step <= 0:
        return 1.0
    exp = math.floor(math.log10(raw_step))
    base = 10.0 ** exp
    for mult in NICE_STEPS:
        cand = mult * base
        if cand + 1e-12 >= raw_step:
            return round(cand, 10)
    return round(10.0 * base, 10)


def _begin(lo: float, hi: float, room: float, from_zero: bool) -> Tuple[float, float]:
    """Where an axis begins and what 1 cm of it is. From zero, unless the readings would be squeezed into the far half."""
    if from_zero and 0 <= lo <= 0.5 * hi:
        return 0.0, _pick_nice_step(hi / room)
    span = hi - lo if hi - lo > 1e-9 * max(1e-9, abs(hi)) else abs(hi)                  # every reading the same: as large as it is
    step = _pick_nice_step(span / room)
    begin = round(math.floor(lo / step + 1e-9) * step, 10)
    step = _pick_nice_step(max(hi - begin, span) / room)
    return round(math.floor(begin / step + 1e-9) * step, 10) + 0.0, step


def auto_scale(
    xs: Sequence[float],
    ys: Sequence[float],
    landscape: bool = False,
    grid_w_cm: int = 18,
    grid_h_cm: int = 27,
    ox: int = 1,
    oy: int = 2,
    start_x_zero: bool = True,
    start_y_zero: bool = True,
) -> Dict[str, Any]:
    """Choose comfortable 1 cm scale steps so all readings fill the 18×27 (or 27×18) grid cleanly."""
    W = grid_h_cm if landscape else grid_w_cm
    H = grid_w_cm if landscape else grid_h_cm
    avail_x = max(2, W - ox - 0.5)
    avail_y = max(2, H - oy - 0.8)

    if not xs or not ys:
        return {
            "x0": 0.0, "xstep": 1.0, "y0": 0.0, "ystep": 10.0,
            "ox": ox, "oy": oy, "xlabels_every": 1, "ylabels_every": 1,
            "suggest_landscape": False,
        }

    max_x = max(xs)
    x0, xstep = _begin(min(xs), max_x, avail_x, start_x_zero)
    y0, ystep = _begin(min(ys), max(ys), avail_y, start_y_zero)

    # Comfortable label spacing so numbers never crowd
    xe = 2 if (len(f"{x0 + xstep:g}") >= 4 and not landscape) else 1
    ye = 2 if (ystep >= 50 and H >= 24) else 1

    # Suggest landscape if readings have many wide X steps relative to Y height
    suggest_land = (len(xs) >= 18 and (max_x - x0) / max(xstep, 1e-9) > 15.0 and not landscape)

    return {
        "x0": x0,
        "xstep": xstep,
        "y0": y0,
        "ystep": ystep,
        "ox": ox,
        "oy": oy,
        "xlabels_every": xe,
        "ylabels_every": ye,
        "suggest_landscape": suggest_land,
    }


def auto_place_box(
    pts_uv: Sequence[Tuple[float, float]],
    curve_uv: Sequence[Tuple[float, float]],
    box_w: float,
    box_h: float,
    W: int,
    H: int,
    ox: int,
    oy: int,
) -> Tuple[float, float]:
    """Select an empty corner inside the grid that minimizes/eliminates overlap with curve and points."""
    margin_r = 0.1
    margin_t = 0.2
    candidates = [
        (round(W - box_w - margin_r, 2), round(H - margin_t, 2)),          # Top-Right (the usual place)
        (round(ox + 0.4, 2), round(H - margin_t, 2)),                       # Top-Left
        (round(W - box_w - margin_r, 2), round(oy + box_h + 0.4, 2)),       # Bottom-Right
        (round(ox + 0.4, 2), round(oy + box_h + 0.4, 2)),                   # Bottom-Left
    ]
    # Also try mid-upper positions if corners are busy
    candidates.append((round(max(ox + 0.4, (W + ox - box_w) / 2.0), 2), round(H - margin_t, 2)))

    all_uv = list(pts_uv) + list(curve_uv[:: max(1, len(curve_uv) // 240)])
    pad = 0.25

    def _hits(u0: float, v_top: float) -> int:
        u1 = u0 + box_w
        v_bot = v_top - box_h
        cnt = 0
        for u, v in all_uv:
            if (u0 - pad) <= u <= (u1 + pad) and (v_bot - pad) <= v <= (v_top + pad):
                cnt += 1
        return cnt

    best_uv = candidates[0]
    best_score = _hits(*best_uv)
    if best_score == 0:
        return best_uv

    for cand in candidates[1:]:
        sc = _hits(*cand)
        if sc < best_score:
            best_score = sc
            best_uv = cand
            if sc == 0:
                break
    return best_uv


# ---------------------------------------------------------------------------
# 4. Complete Spec Builder (Compatible with graph_on_paper.py 100%)
# ---------------------------------------------------------------------------

def default_figure_model(fig_num: int = 1) -> Dict[str, Any]:
    """Return a clean editable figure configuration dictionary."""
    return {
        "name": f"Fig {fig_num}",
        "fig_num": fig_num,
        "x": [],
        "y": [],
        "xlabel": "L.L (volt)",
        "ylabel": "C/R",
        "analysis_type": "photo_peak",
        "peak_x_min": 1.5,
        "background": None,      # [x, x], one on each side of the photopeak: the line between them is subtracted
        "series_name": "",       # the name of x, y when there are more
        "more": [],              # other series on the same sheet: [{"x": [...], "y": [...], "name": "740 V"}, ...]
        "curve_mode": "matlab",  # matlab | pchip | smooth | straight | none
        "show_guides": True,
        "show_guide_labels": True,
        "auto_scale": True,
        "landscape": False,
        "x0": 0.0,
        "xstep": 0.2,
        "y0": 0.0,
        "ystep": 50.0,
        "ox": 1,
        "oy": 2,
        "xlabels_every": 1,
        "ylabels_every": 2,
        "point_values": False,
        "grid_mode": "print",  # print | paper
        "title_lines": [
            f"Fig. ({fig_num})",
            "The relation between C/R",
            "and L.L at V = 730 V",
            "t = 10 s, w = 0.1",
        ],
        "box_mode": "auto",  # auto | custom | blank | hidden
        "box_auto_pos": True,
        "box_u": 13.6,
        "box_v": 26.8,
        "box_w": 4.3,
        "box_line_h": 0.42,
        "box_blank_lines": 7,
        "box_custom_lines": [],
        "note_auto": True,
        "note": "",
        "zoom_range": None,  # [lo, hi] when zoomed photo peak
    }


def axis_number(v: float, step: float = 1.0) -> str:
    """A number on an axis, as short as it can be without losing anything: 0.3, 1234567, 6e-10. The engine's fmt() is the same."""
    if abs(v) < 1e-9 * abs(step):
        return "0"
    return f"{round(v, 6) if abs(v) >= 1e-4 else v:.10g}"


ASIDE = ("recipe", "recipe_of", "grid_mode", "name", "fig_num")


def mark(fig_cfg: Dict[str, Any]) -> str:
    """What a figure is made of, to know whether anything was changed since its recipe was opened."""
    return json.dumps({k: v for k, v in fig_cfg.items() if k not in ASIDE}, ensure_ascii=False, sort_keys=True)


def build_graph_spec(fig_cfg: Dict[str, Any], settings: Optional[Dict[str, Any]] = None) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Build a 100%-compatible graph_on_paper.py JSON spec + analysis result from a figure model."""
    s = settings or {"grid_w_cm": 18, "grid_h_cm": 27}
    recipe = fig_cfg.get("recipe")
    if recipe and fig_cfg.get("recipe_of") == mark(fig_cfg):          # opened and not changed: the graph of the file itself, to the letter
        spec = copy.deepcopy(recipe)
        spec["grid"] = "print" if fig_cfg.get("grid_mode", "print") == "print" else None
        return spec, run_analysis(fig_cfg.get("analysis_type", "none"), *in_order([float(v) for v in fig_cfg["x"]], [float(v) for v in fig_cfg["y"]]), x_min=float(fig_cfg.get("peak_x_min", 0.0)), xlabel=fig_cfg["xlabel"], ylabel=fig_cfg["ylabel"])
    xs_all = [float(v) for v in fig_cfg.get("x", [])]
    ys_all = [float(v) for v in fig_cfg.get("y", [])]
    zoom = fig_cfg.get("zoom_range")

    # Run analysis on FULL readings first (so zoomed photo peak still shows exact full-spectrum P.P/E1/E2!)
    analysis_kind = fig_cfg.get("analysis_type", "photo_peak")
    x_min = float(fig_cfg.get("peak_x_min", 0.0))
    labels = {"xlabel": fig_cfg.get("xlabel", "L.L (volt)"), "ylabel": fig_cfg.get("ylabel", "C/R")}
    xs_up, ys_up = in_order(xs_all, ys_all)
    analysis = run_analysis(analysis_kind, *((xs_up, ys_up) if analysis_kind == "photo_peak" else (xs_all, ys_all)), x_min=x_min, background=fig_cfg.get("background"), **labels)
    more = [{"x": [float(v) for v in m["x"]], "y": [float(v) for v in m["y"]], "name": str(m.get("name", ""))} for m in fig_cfg.get("more") or []]
    if len(more) >= len(SERIES):
        raise ValueError(f"one sheet holds {len(SERIES)} series at most")

    # Curve generation
    curve_mode = fig_cfg.get("curve_mode", "matlab")
    curve_pts: List[List[float]] = []
    bell_meta = None
    line_style = "straight"

    if len(xs_all) >= 2:
        if curve_mode == "matlab":
            peak_k = analysis.get("k") if analysis.get("type") == "photo_peak" else None
            curve_pts, bell_meta = curve_for_matlab(xs_up, ys_up, peak_k=peak_k)
        elif curve_mode == "pchip":
            curve_pts, _ = curve_for_matlab(xs_up, ys_up, peak_k=None)
        elif curve_mode == "smooth":
            line_style = "smooth"
        elif curve_mode == "straight":
            if analysis.get("type") == "linear_fit" and analysis.get("ok"):
                m = analysis["slope"]
                b = analysis["intercept"]
                curve_pts = [[xv, m * xv + b] for xv in (min(xs_all), max(xs_all))]
            else:
                line_style = "straight"
        elif curve_mode == "none":
            line_style = "none"

    for m, (colour, mark_) in zip(more, SERIES[1:]):
        m.update(line_color=colour, marker=mark_, marker_color=colour, line=line_style)
        if curve_mode in ("matlab", "pchip") and len(m["x"]) >= 2:
            m["curve"] = curve_for_matlab(*in_order(m["x"], m["y"]))[0]

    # Apply zoom window if requested (magnified photo peak)
    xs_plot, ys_plot = xs_all, ys_all
    if zoom and len(zoom) == 2:
        lo, hi = float(zoom[0]), float(zoom[1])
        keep = [idx for idx in range(len(xs_all)) if lo - 1e-9 <= xs_all[idx] <= hi + 1e-9]
        xs_plot = [xs_all[idx] for idx in keep]
        ys_plot = [ys_all[idx] for idx in keep]
        if curve_pts:
            curve_pts = [p for p in curve_pts if lo - 1e-9 <= p[0] <= hi + 1e-9]

    # Scale calculation
    land = bool(fig_cfg.get("landscape", False))
    W = int(s.get("grid_h_cm", 27)) if land else int(s.get("grid_w_cm", 18))
    H = int(s.get("grid_w_cm", 18)) if land else int(s.get("grid_h_cm", 27))
    ox = int(fig_cfg.get("ox", 1))
    oy = int(fig_cfg.get("oy", 2))

    if fig_cfg.get("auto_scale", True):
        sc = auto_scale(
            [*xs_plot, *(v for m in more for v in m["x"])], [*ys_plot, *(v for m in more for v in m["y"])],
            landscape=land,
            grid_w_cm=int(s.get("grid_w_cm", 18)),
            grid_h_cm=int(s.get("grid_h_cm", 27)),
            ox=ox, oy=oy,
            start_x_zero=(zoom is None),
            start_y_zero=True,
        )
        x0, xstep, y0, ystep = sc["x0"], sc["xstep"], sc["y0"], sc["ystep"]
        xe, ye = sc["xlabels_every"], sc["ylabels_every"]
        if zoom:
            x0 = float(zoom[0])
    else:
        x0 = float(fig_cfg.get("x0", 0.0))
        xstep = max(1e-9, float(fig_cfg.get("xstep", 0.2)))
        y0 = float(fig_cfg.get("y0", 0.0))
        ystep = max(1e-9, float(fig_cfg.get("ystep", 50.0)))
        xe = max(1, int(fig_cfg.get("xlabels_every", 1)))
        ye = max(1, int(fig_cfg.get("ylabels_every", 1)))

    # Guide lines & labels (green P.P/2, E1, E2; red E max / P.P)
    segments: List[List[Any]] = []
    texts: List[List[Any]] = []
    show_guides = bool(fig_cfg.get("show_guides", True))
    show_labels = bool(fig_cfg.get("show_guide_labels", True))

    if show_guides and analysis.get("ok") and analysis.get("type") == "photo_peak":
        pp = analysis["PP"]
        half = analysis["half"]
        emax = analysis["Emax"]
        e1 = analysis["E1"]
        e2 = analysis["E2"]
        dec = analysis["dec"]
        under = lambda x: background_at(analysis, x)                   # the guides stand on the background, when there is one
        top = pp + under(emax)
        segments = [
            [e1, half + under(e1), e2, half + under(e2), GREEN_GUIDE],
            [e1, y0, e1, half + under(e1), GREEN_GUIDE],
            [e2, y0, e2, half + under(e2), GREEN_GUIDE],
            [emax, y0, emax, top, RED_GUIDE],
        ]
        if analysis.get("background"):
            segments.append(analysis["background"])
        if zoom:
            segments.append([x0, top, emax, top, RED_GUIDE])
            if show_labels:
                texts = [
                    [x0 + 0.4 * xstep, top + 0.35 * ystep, f"P.P = {pp:g}", "left", RED_GUIDE],
                    [e2 + 0.4 * xstep, half + under(e2) + 0.35 * ystep, f"P.P/2 = {half:g}", "left", GREEN_GUIDE],
                    [e1 - 0.16 * xstep, y0 + 1.0 * ystep, f"E1 = {e1:.{dec}f}", "right", GREEN_GUIDE],
                    [e2 + 0.16 * xstep, y0 + 1.0 * ystep, f"E2 = {e2:.{dec}f}", "left", GREEN_GUIDE],
                    [emax + 0.16 * xstep, y0 + 0.4 * ystep, f"E max = {emax:g}", "left", RED_GUIDE],
                ]
        elif show_labels:
            texts = [
                [emax - 0.3 * xstep - ((emax - e1) / 2 if analysis.get("background") else 0), top, f"P.P = {pp:g}", "right", RED_GUIDE],
                [e2 + 0.4 * xstep, half + under(e2), f"P.P/2 = {half:g}", "left", GREEN_GUIDE],
                [e1 - 0.15 * xstep, y0 + 0.35 * ystep, "E1", "right", GREEN_GUIDE],
                [e2 + 0.15 * xstep, y0 + 0.35 * ystep, "E2", "left", GREEN_GUIDE],
                [emax, y0 - 0.95 * ystep, "E max", "center", RED_GUIDE],
            ]

    # White info box (auto-populated, custom edited, handwriting blank, or hidden)
    box_mode = fig_cfg.get("box_mode", "auto")
    box_spec: Optional[Dict[str, Any]] = None
    if box_mode != "hidden":
        if box_mode == "blank":
            n_blank = max(2, int(fig_cfg.get("box_blank_lines", 7)))
            box_lines = ["Fig. (    )"] + [""] * (n_blank - 1)
            lh = float(fig_cfg.get("box_blank_line_h", 0.7))
        elif box_mode == "custom" and fig_cfg.get("box_custom_lines"):
            box_lines = list(fig_cfg["box_custom_lines"])
            lh = float(fig_cfg.get("box_line_h", 0.42))
        else:
            title_lines = [ln for ln in fig_cfg.get("title_lines", []) if ln is not None]
            box_lines = list(title_lines) + list(analysis.get("box_results", []))
            lh = float(fig_cfg.get("box_line_h", 0.42))
        keys = []
        if more:                                                       # which series is which
            keys = [[len(box_lines) + n, colour, mark_] for n, (colour, mark_) in enumerate(SERIES[:len(more) + 1])]
            box_lines += [str(fig_cfg.get("series_name", "")), *(m["name"] for m in more)]

        box_w = float(fig_cfg.get("box_w", 4.3))
        box_h = lh * len(box_lines) + 0.3
        if fig_cfg.get("box_auto_pos", True):
            pts_uv = [(ox + (xv - x0) / xstep, oy + (yv - y0) / ystep) for xv, yv in zip([*xs_plot, *(v for m in more for v in m["x"])], [*ys_plot, *(v for m in more for v in m["y"])])]
            cur_uv = [(ox + (p[0] - x0) / xstep, oy + (p[1] - y0) / ystep) for p in [*curve_pts, *(p for m in more for p in m.get("curve", []))]]
            bu, bv = auto_place_box(pts_uv, cur_uv, box_w, box_h, W, H, ox, oy)
        else:
            bu = float(fig_cfg.get("box_u", round(W - box_w - 0.1, 2)))
            bv = float(fig_cfg.get("box_v", round(H - 0.2, 2)))
        box_spec = {
            "u": bu,
            "v": bv,
            "w": box_w,
            "lines": box_lines,
            "bold": 1,
            "size": 7.5,
            "line_h": lh,
        }
        if keys:
            box_spec["keys"] = keys

    # Bottom note line ("MATLAB curve.  x: 1 cm = ...; y: 1 cm = ...")
    if fig_cfg.get("note_auto", True):
        x_u = _unit_from_label(labels["xlabel"], "")
        y_u = _unit_from_label(labels["ylabel"], "counts" if re.match(r"(C[./]?R|N|counts?)\b", labels["ylabel"], re.I) else "")
        prefix = "Smooth curve.   " if curve_mode in ("matlab", "pchip") else ""
        note_text = f"{prefix}x: 1 cm = {xstep:g} {x_u}".rstrip() + f";  y: 1 cm = {ystep:g} {y_u}".rstrip()
    else:
        note_text = str(fig_cfg.get("note", ""))

    spec: Dict[str, Any] = {
        "x": xs_plot,
        "y": ys_plot,
        "xlabel": fig_cfg.get("xlabel", "L.L (volt)"),
        "ylabel": fig_cfg.get("ylabel", "C/R"),
        "x0": x0,
        "xstep": xstep,
        "y0": y0,
        "ystep": ystep,
        "ox": ox,
        "oy": oy,
        "landscape": land,
        "line": line_style,
        "curve": curve_pts if curve_pts else None,
        "line_color": MATLAB_BLUE,
        "line_width": 1.0,
        "marker": "o",
        "marker_color": MATLAB_MARKER,
        "grid": "print" if fig_cfg.get("grid_mode", "print") == "print" else None,
        "xlabels_every": xe,
        "ylabels_every": ye,
        "point_values": bool(fig_cfg.get("point_values", False)),
        "segments": segments,
        "texts": texts,
        "note": note_text,
    }
    if more:
        spec["series"] = more
        spec["marker_color"] = SERIES[0][0]
    if box_spec is not None:
        spec["box"] = box_spec
    if bell_meta is not None:
        spec["_bell"] = bell_meta
    if recipe:                                                         # changed: what is not made here comes from the file
        for k in ("title", "marker", "marker_color", "line_color", "line_width"):
            if k in recipe:
                spec[k] = recipe[k]
            elif k == "marker":
                spec.pop("marker")                                     # red crosses, as the file has them
        if recipe.get("tables") and [float(v) for v in recipe.get("x", [])] == xs_plot and [float(v) for v in recipe.get("y", [])] == ys_plot:
            spec["tables"] = copy.deepcopy(recipe["tables"])           # a table of other readings would lie
    return spec, analysis


def make_zoom_figure(source_fig: Dict[str, Any], new_fig_num: int, lo: Optional[float] = None, hi: Optional[float] = None) -> Dict[str, Any]:
    """Create a Fig. (4)-style magnified photo-peak figure from a parent spectrum figure."""
    zf = json.loads(json.dumps(source_fig))
    xs, ys = in_order([float(v) for v in zf.get("x", [])], [float(v) for v in zf.get("y", [])])
    analysis = analyse_photo_peak(xs, ys, x_min=float(zf.get("peak_x_min", 0.0)))

    if lo is None or hi is None:
        emax = analysis.get("Emax", xs[len(xs) // 2] if xs else 2.0)
        lo, hi = emax - 0.3, emax + 0.4                                # the usual window, in volts
        inside = sum(lo <= xv <= hi for xv in xs)
        if inside < 5 or inside > 0.6 * len(xs):                       # x is of another size: as wide as the peak asks
            w = analysis.get("FWHM") or (xs[-1] - xs[0]) / 8
            lo, hi = analysis.get("E1", emax) - 1.5 * w, analysis.get("E2", emax) + 1.9 * w
        digits = 2 - math.floor(math.log10(max(hi - lo, 1e-9)) + 1e-9) - 1
        lo, hi = round(max(xs[0] if xs else 0.0, lo), max(digits, 0)), round(min(xs[-1] if xs else hi, hi), max(digits, 0))

    parent_num = source_fig.get("fig_num", 1)
    zf["fig_num"] = new_fig_num
    zf["name"] = f"Fig {new_fig_num} (photo peak)"
    zf["zoom_range"] = [lo, hi]
    zf["auto_scale"] = False
    zf["x0"] = lo
    zf["xstep"] = _pick_nice_step((hi - lo) / (24.5 if zf.get("landscape") else 16.5))
    zf["xlabels_every"] = 2
    zf["ylabels_every"] = 2
    # Auto-pick comfortable ystep for magnified peak height
    peak_y = max((y for x, y in zip(xs, ys) if lo - 1e-9 <= x <= hi + 1e-9), default=100.0)
    zf["ystep"] = _pick_nice_step(peak_y / 21.0)
    zf["y0"] = 0.0

    extra_meta = source_fig.get("title_lines", [])[-1] if source_fig.get("title_lines") else ""
    x_name = _name_from_label(zf.get("xlabel", "")) or "x"
    zf["title_lines"] = [
        f"Fig. ({new_fig_num})",
        f"The photo peak of Fig. ({parent_num})",
        f"(magnified, {x_name} {lo:g} to {hi:g})",
        extra_meta,
    ]
    zf["box_mode"] = "auto"
    zf["box_auto_pos"] = True
    return zf


# ---------------------------------------------------------------------------
# 5. Clipboard (Excel/WPS), CSV, Legacy JSON & Built-in Experiment Loaders
# ---------------------------------------------------------------------------

DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫−", "0123456789.-")


def number(text: str) -> float:
    """A reading as people and Excel write it: 0.1, 0,1, 1,111 (a thousand), Arabic digits, a true minus. ValueError otherwise."""
    s = str(text).strip().translate(DIGITS).replace("\u00a0", "")
    if re.fullmatch(r"-?[1-9]\d{0,2}(,\d{3})+(\.\d+)?", s):
        s = s.replace(",", "")
    v = float(s.replace(",", ".") if "." not in s else s)
    if not math.isfinite(v):
        raise ValueError(text)
    return v


def rows_of(text: str) -> List[List[str]]:
    """The cells of a pasted or saved table, whatever parts them: Tab, a semicolon, a comma, or only spaces."""
    lines = [ln for ln in (text or "").splitlines() if ln.strip()]
    if not lines:
        return []
    mark = next((d for d in ("\t", ";") if d in lines[0]), None)
    if mark is None and all(len(ln.split()) >= 2 and "," not in re.sub(r"\d,\d", "", ln) for ln in lines[1:] or lines):
        return [ln.split() for ln in lines]                            # «0,1  266»: spaces part them, the comma is a decimal point
    return [r for r in csv.reader(io.StringIO("\n".join(lines)), delimiter=mark or ",") if any(c.strip() for c in r)]


def xy_of(rows: Sequence[Sequence[Any]], columns: Optional[Tuple[int, int]] = None) -> Dict[str, Any]:
    """Two columns as readings (the first two that hold numbers, unless told), their headings, how many lines were not two numbers, how
    many columns of numbers the table has, and the columns passed over: what is left out is never left out in silence."""
    numeric, passed = number_columns(rows), []
    if columns is None:
        columns = (numeric[0], numeric[1]) if len(numeric) >= 2 else (1, 2)
        for k in range(1, columns[1]):                                 # words before them: a title over the table, a column of times
            said = next((str(r[k - 1]).strip() for r in rows if len(r) >= k and str(r[k - 1]).strip()), "")
            if said and k != columns[0]:
                passed.append((k, said))
    a, b = columns[0] - 1, columns[1] - 1
    if min(a, b) < 0:
        raise ValueError("columns are counted from 1")
    xs: List[float] = []
    ys: List[float] = []
    head, left = None, 0
    for i, r in enumerate(rows):
        cells = [str(c).strip() for c in r]
        try:
            x, y = number(cells[a]), number(cells[b])
        except (ValueError, IndexError):
            if not xs and head is None and len(cells) > max(a, b) and cells[a] and cells[b]:
                head = (cells[a], cells[b])
            elif any(cells):
                left += 1
            continue
        xs.append(x)
        ys.append(y)
    return {"x": xs, "y": ys, "xlabel": head[0] if head else "", "ylabel": head[1] if head else "", "left": left, "columns": len(numeric), "passed": passed}


def number_columns(rows: Sequence[Sequence[Any]]) -> List[int]:
    """The columns that hold at least two numbers, counted from 1."""
    count: Dict[int, int] = {}
    for r in rows:
        for i, c in enumerate(r):
            try:
                number(c)
            except ValueError:
                continue
            count[i] = count.get(i, 0) + 1
    return sorted(i + 1 for i, n in count.items() if n >= 2)


def parse_pasted_xy(raw_text: str) -> Dict[str, Any]:
    """Two columns copied from Excel, WPS or a CSV."""
    return xy_of(rows_of(raw_text))


def load_xy(path: Path, columns: Optional[Tuple[int, int]] = None) -> Dict[str, Any]:
    """The readings of a .csv, .tsv, .txt or .xlsx file (the Arabic code page too: older Excels save in it)."""
    path = Path(path)
    if path.suffix.lower() == ".xlsx":
        spec = importlib.util.spec_from_file_location("graph_figure_mode", TOOL_DIR / "figure_mode.py")
        fm = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fm)
        return xy_of(fm.read_xlsx_rows(path), columns)
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1256", errors="replace")
    return xy_of(rows_of(text), columns)


def fig_model_from_legacy_json(spec_path: Path, fig_num: int = 1) -> Dict[str, Any]:
    """Import an existing graph_on_paper.py JSON spec cleanly into a Studio figure model."""
    raw = json.loads(Path(spec_path).read_text(encoding="utf-8-sig"))
    m = default_figure_model(fig_num)
    m["name"] = spec_path.stem
    m["x"] = [float(v) for v in raw.get("x", [])]
    m["y"] = [float(v) for v in raw.get("y", [])]
    m["xlabel"] = raw.get("xlabel", "L.L (volt)")
    m["ylabel"] = raw.get("ylabel", "C/R")
    m["auto_scale"] = False
    m["x0"] = float(raw.get("x0", 0.0))
    m["xstep"] = float(raw.get("xstep", 0.2))
    m["y0"] = float(raw.get("y0", 0.0))
    m["ystep"] = float(raw.get("ystep", 50.0))
    m["ox"] = int(raw.get("ox", 1))
    m["oy"] = int(raw.get("oy", 2))
    m["landscape"] = bool(raw.get("landscape", False))
    m["xlabels_every"] = int(raw.get("xlabels_every", 1))
    m["ylabels_every"] = int(raw.get("ylabels_every", 1))
    m["point_values"] = bool(raw.get("point_values", False))
    m["grid_mode"] = "print" if raw.get("grid") == "print" else "paper"
    m["curve_mode"] = "matlab" if raw.get("curve") else raw.get("line", "straight")
    m["note_auto"] = False
    m["note"] = raw.get("note", "")

    if raw.get("box"):
        b = raw["box"]
        m["box_mode"] = "custom"
        m["box_auto_pos"] = False
        m["box_u"] = float(b.get("u", 13.6))
        m["box_v"] = float(b.get("v", 26.8))
        m["box_w"] = float(b.get("w", 4.3))
        m["box_line_h"] = float(b.get("line_h", 0.42))
        m["box_custom_lines"] = list(b.get("lines", []))
        m["title_lines"] = list(b.get("lines", []))[:4]
    else:
        m["box_mode"] = "hidden"

    # Detect if this is a photo-peak spectrum (vs generic test line)
    if raw.get("segments"):
        m["analysis_type"] = "photo_peak"
        m["peak_x_min"] = 2.4 if (m["x"] and max(m["x"]) >= 3.5) else 1.5
        if m["x"] and m["x0"] > 0.5:
            m["zoom_range"] = [m["x0"], max(m["x"])]
    else:
        m["analysis_type"] = "none"
    m["recipe"], m["recipe_of"] = raw, ""
    m["recipe_of"] = mark(m)
    return m


def build_builtin_experiment(exp_key: str) -> Dict[str, Any]:
    """A project ready to change: the readings of experiment 6 or 7, or the line that tests the printer."""
    if exp_key not in ("exp06", "exp07") or not READINGS.is_file():
        if SAMPLE.is_file():
            return {"project_name": "Test line", "figures": [fig_model_from_legacy_json(SAMPLE, 1)]}
        return {"project_name": "New project", "figures": [default_figure_model(1)]}
    spec = importlib.util.spec_from_file_location("graph_e67_data", READINGS)
    e67_data = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(e67_data)

    figs: List[Dict[str, Any]] = []
    if exp_key == "exp06":
        for n, v in enumerate((730, 740, 750), 1):
            c = e67_data.E6[v]
            f = default_figure_model(n)
            f["name"] = f"Fig {n} - V = {v} V"
            f["x"] = e67_data.LL(len(c))
            f["y"] = list(c)
            f["peak_x_min"] = 1.5
            f["auto_scale"] = False
            f["x0"], f["xstep"], f["y0"], f["ystep"] = 0.0, 0.2, 0.0, 50.0
            f["xlabels_every"], f["ylabels_every"] = 1, 2
            f["title_lines"] = [f"Fig. ({n})", "The relation between C/R", f"and L.L at V = {v} V", "t = 10 s, w = 0.1"]
            figs.append(f)
        for n, (v, lo, hi) in enumerate(((730, 1.7, 2.4), (740, 1.9, 2.6), (750, 2.2, 2.9)), 4):
            zf = make_zoom_figure(figs[n - 4], n, lo=lo, hi=hi)
            zf["name"] = f"Fig {n} - V = {v} V (photo peak)"
            zf["ystep"] = 40.0
            zf["title_lines"] = [
                f"Fig. ({n})",
                f"The photo peak of Fig. ({n - 3})",
                f"(magnified, L.L {lo:g} to {hi:g})",
                f"V = {v} V, t = 10 s, w = 0.1",
            ]
            figs.append(zf)
        return {"project_name": "Exp 06 — Scintillation Detector High Voltage", "figures": figs}

    if exp_key == "exp07":
        for n, (w, ys) in enumerate(((0.1, 40.0), (0.2, 80.0), (0.3, 120.0)), 1):
            c = e67_data.E7[w]
            f = default_figure_model(n)
            f["name"] = f"Fig {n} - W = {w:g}"
            f["x"] = e67_data.LL(len(c))
            f["y"] = list(c)
            f["peak_x_min"] = 2.4
            f["auto_scale"] = False
            f["x0"], f["xstep"], f["y0"], f["ystep"] = 0.0, 0.25, 0.0, ys
            f["xlabels_every"], f["ylabels_every"] = 2, 1
            f["title_lines"] = [f"Fig. ({n})", "The relation between C/R", f"and L.L for W = {w:g}", "V = 770 V, t = 10 s"]
            figs.append(f)
        for n, (w, ys) in enumerate(((0.1, 25.0), (0.2, 75.0), (0.3, 150.0)), 4):
            zf = make_zoom_figure(figs[n - 4], n, lo=2.6, hi=3.3)
            zf["name"] = f"Fig {n} - W = {w:g} (photo peak)"
            zf["ystep"] = ys
            zf["title_lines"] = [
                f"Fig. ({n})",
                f"The photo peak of Fig. ({n - 3})",
                "(magnified, L.L 2.6 to 3.3)",
                f"W = {w:g}, V = 770 V, t = 10 s",
            ]
            figs.append(zf)
        return {"project_name": "Exp 07 — Scintillation Detector Window Width", "figures": figs}
