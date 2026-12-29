"""Print a graph directly onto a real sheet of A4 graph paper (no grid is printed: the paper has it).

Usage (from this folder):
  py graph_on_paper.py readings.csv             -> readings.pdf, the scale chosen for you, and "readings - graph.json" to change it by
                                                   (.csv, .tsv, .txt or .xlsx: two columns, x then y, their titles in the first line)
      --analysis photo_peak | linear_fit           the photopeak (E max, E1, E2, FWHM, R) or the least-squares line, worked out,
                                                   drawn on the sheet, and its steps printed for the report
      --peak-from X                                look for the photopeak above this x (past the noise and the Compton edge)
      --background X1,X2                           take a background away first: the straight line between the readings at these two x,
                                                   one on each side of the photopeak
      --columns 2,3                                which two columns are x and y, when they are not the first two
      --columns 1,2,3,4                            x, then up to four y: several series on one sheet, each with its colour and mark
      --xlabel, --ylabel TEXT                      the titles of the axes, instead of the table's own
      --landscape                                  x along the long side of the sheet
      --real-paper                                 no grid is printed: the sheet in the printer is real graph paper
  py graph_on_paper.py --calibrate              -> calibration.pdf  (print it once on plain paper, then on graph paper)
  py graph_on_paper.py spec.json                -> <spec name>.pdf  (print at 100%, Actual size)
  py graph_on_paper.py spec.json --preview      -> same, plus a faint grid, for checking on screen only

settings.json  (measured on YOUR graph paper, in mm):
  grid_left_mm / grid_top_mm : distance from the sheet's left / top edge to the grid's outer left / top line
  grid_w_cm / grid_h_cm      : grid size in cm (18 x 27 is common; measure yours)
  shift_x_mm / shift_y_mm    : printer correction found with the calibration page (+x = move print right, +y = move down)

spec.json:
  x, y            : data lists
  xlabel, ylabel  : axis titles (e.g. "V (volt)", "Counts")
  x0, xstep       : x value at the origin, x units per 1 cm
  y0, ystep       : y value at the origin, y units per 1 cm
  ox, oy          : origin position in cm from the grid's left / bottom line (default 2, 2)
  landscape       : true = x axis along the long side of the paper (turn the sheet 90 deg clockwise to read it)
  line            : "straight" | "smooth" | "none"
  series          : optional other series on the same sheet: [{"x", "y", "name", "curve", "line_color", "marker", "marker_color"}, ...]
  curve           : optional [[x, y], ...] drawn as a line instead of joining the points
  xlabels_every, ylabels_every : print a number every N cm (default 1)
  point_values    : true = write each y value beside its point
  title, note     : optional text above / below the grid
  grid            : "print" = draw a full graph-paper grid (mm / cm / 5 cm) for printing on plain white paper
  marker          : "o", "s", "^" or "D" = open marks, "o" as MATLAB has them (default: red crosses); marker_color, line_color, line_width
  segments        : optional [[x1, y1, x2, y2], ...] dashed guide lines (data units)
  texts           : optional [[x, y, "text", "left"|"right"|"center"], ...] labels (data units)

"mode": "figure" in a spec sends it to figure_mode.py: a figure for a report instead of a sheet of graph paper.

From Python: build_figure(), plot(), plot_multi_pdf(), render_png_bytes(), load_settings(), save_settings().
"""
import io
import json, sys, os, argparse, time, zipfile
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.ft2font
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.collections import LineCollection
from matplotlib.patches import Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
A4W, A4H = 210.0, 297.0
FONT = {'family': 'serif', 'serif': ['Times New Roman', 'STIXGeneral', 'DejaVu Serif', 'DejaVu Sans']}      # the last has Arabic letters where there is no Times
plt.rc('font', **FONT)
plt.rc('mathtext', fontset='stix')

DEFAULT_SETTINGS = {'grid_left_mm': 15.0, 'grid_top_mm': 13.5, 'grid_w_cm': 18, 'grid_h_cm': 27, 'shift_x_mm': 0.0, 'shift_y_mm': 0.0}
SETTINGS = Path(HERE) / 'settings.json'


def load_settings(settings_path=None):
    """Where the grid is on the paper. No file: the usual numbers. A file that another program holds is asked for again for a
    second; one that cannot be read raises, for a graph printed in the wrong place wastes the sheet without a word."""
    p, s = Path(settings_path) if settings_path else SETTINGS, dict(DEFAULT_SETTINGS)
    for left in range(9, -1, -1):
        try:
            s.update(json.loads(p.read_text(encoding='utf-8-sig')))
            return s
        except FileNotFoundError:
            return s
        except OSError:
            if not left:
                raise
            time.sleep(0.1)


def save_settings(new, settings_path=None):
    """The measurements in `new` over what is there; written whole or not at all."""
    p = Path(settings_path) if settings_path else SETTINGS
    s = {**load_settings(p), **{k: new[k] for k in DEFAULT_SETTINGS if k in new}}
    tmp = p.with_name(p.name + '.tmp')
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(s, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    for left in range(9, -1, -1):
        try:
            os.replace(tmp, p)
            return p
        except PermissionError:
            if not left:
                raise
            time.sleep(0.1)


def page():
    fig = plt.figure(figsize=(A4W / 25.4, A4H / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, A4W)
    ax.set_ylim(A4H, 0)          # mm, y downward like a ruler from the top edge
    ax.axis('off')
    return fig, ax


def frame(s, landscape):
    """Return f(u, v) -> page mm for grid coordinates in cm (u right, v up, origin = grid bottom-left as the reader sees it)."""
    L = s['grid_left_mm'] + s['shift_x_mm']
    T = s['grid_top_mm'] + s['shift_y_mm']
    W, H = s['grid_w_cm'], s['grid_h_cm']
    if not landscape:
        return (lambda u, v: (L + u * 10, T + (H - v) * 10)), W, H, 0
    # landscape: x along the long side. The reader turns the sheet 90 deg CLOCKWISE (the paper's top edge goes to
    # the right): x grows up the page, y grows from the right edge to the left, text reads bottom-to-top.
    return (lambda u, v: (L + (W - v) * 10, T + (H - u) * 10)), H, W, 90


def text(ax, P, u, v, s, size=9, ha='center', va='center', rot=0, **kw):
    x, y = P(u, v)
    ax.text(x, y, s, fontsize=size, ha=ha, va=va, rotation=rot, rotation_mode='anchor', **kw)


def calibrate(out, settings=None):
    s = dict(settings) if settings is not None else load_settings()
    fig, ax = page()
    P, W, H, _ = frame(s, False)
    k = dict(color='black', lw=0.4)
    # thin marks at every cm along the four grid edges, crosses at corners and centre
    for u in range(W + 1):
        for v in (0, H):
            x, y = P(u, v); d = 3 if u % 5 == 0 else 1.5
            ax.plot([x, x], [y - d, y + d], **k)
    for v in range(H + 1):
        for u in (0, W):
            x, y = P(u, v); d = 3 if v % 5 == 0 else 1.5
            ax.plot([x - d, x + d], [y, y], **k)
    for (u, v) in ((0, 0), (W, 0), (0, H), (W, H), (W / 2, H / 2)):
        x, y = P(u, v)
        ax.plot([x - 6, x + 6], [y, y], color='red', lw=0.3)
        ax.plot([x, x], [y - 6, y + 6], color='red', lw=0.3)
    ax.add_patch(Rectangle((0.6, 0.6), A4W - 1.2, A4H - 1.2, fill=False, lw=0.3, ls=(0, (2, 2)), color='gray'))
    ax.annotate('', xy=(A4W / 2, 5), xytext=(A4W / 2, 25), arrowprops=dict(arrowstyle='->', lw=1))
    ax.text(A4W / 2 + 4, 15, 'TOP of the page: note which edge of your sheet went in first', fontsize=8, va='center')
    lines = [
        'Calibration page.  Print at 100% (Actual size), A4, plain paper first.',
        f"Grid assumed at {s['grid_left_mm']} mm from the left edge and {s['grid_top_mm']} mm from the top edge, "
        f"size {s['grid_w_cm']} x {s['grid_h_cm']} cm; printer shift x {s['shift_x_mm']} mm, y {s['shift_y_mm']} mm.",
        'Lay the print on a graph sheet against a window. Ticks must sit on the 1 cm lines; red crosses on the corners.',
        'If the print sits too far right by d mm: shift_x_mm -= d.  Too low by d mm: shift_y_mm -= d.  Then print again.',
        'Check the 27 cm span: if the ticks drift along the edge, the print is being scaled (choose Actual size / 100%).',
    ]
    for i, t in enumerate(lines):
        ax.text(A4W / 2, A4H / 2 - 18 + i * 7, t, fontsize=7.2, ha='center', color='#333')
    fig.savefig(out)
    plt.close(fig)
    return out


def smooth_path(pts, n=12):
    if len(pts) < 3:
        return pts
    out = []
    for i in range(len(pts) - 1):
        p0 = pts[i - 1] if i > 0 else pts[i]; p1 = pts[i]; p2 = pts[i + 1]; p3 = pts[i + 2] if i + 2 < len(pts) else pts[i + 1]
        for j in range(n):
            t = j / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[c]) + (-p0[c] + p2[c]) * t + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t2 + (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * t3) for c in (0, 1)))
    out.append(pts[-1])
    return out


def arabic_trouble(spec):
    """What would spoil Arabic text in this graph, in words; '' when nothing would."""
    texts = [t for t in _texts(spec) if any('\u0600' <= c <= '\u06ff' for c in t)]
    if texts and not hasattr(matplotlib.ft2font, '__libraqm_version__'):
        return 'this matplotlib writes Arabic letters apart and backwards: pip install -U matplotlib (3.11 or newer, on Python 3.11 or newer)'
    mixed = next((t for t in texts if '$' in t), '')
    return f'Arabic and $...$ in one text come out apart: write the symbol without the dollars in "{mixed}"' if mixed else ''


def _texts(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, (dict, list, tuple)):
        for w in v.values() if isinstance(v, dict) else v:
            yield from _texts(w)


def fmt(v, step=1.0):
    """A number on an axis, as short as it can be without losing anything: 0.3, 1234567, 6e-10."""
    if abs(v) < 1e-9 * abs(step):
        return '0'
    return f'{round(v, 6) if abs(v) >= 1e-4 else v:.10g}'


def build_figure(spec, preview=False, settings=None):
    """The A4 sheet, 210 x 297 mm exactly, and the readings that fall outside its grid."""
    s = dict(settings) if settings is not None else load_settings()
    land = bool(spec.get('landscape'))
    P, W, H, rot = frame(s, land)
    fig, ax = page()
    ox, oy = spec.get('ox', 2), spec.get('oy', 2)
    x0, xs, y0, ys = spec['x0'], spec['xstep'], spec['y0'], spec['ystep']
    U = lambda x: ox + (x - x0) / xs
    V = lambda y: oy + (y - y0) / ys
    full = spec.get('grid') == 'print'   # a real printed graph-paper grid (for plain white paper)
    if preview or full:
        segs, cols, wids = [], [], []                          # one collection instead of 452 lines: the same picture, faster
        if full:   # mm, cm and 5 cm lines, as on real graph paper
            sty = lambda k: ('#d2753d', 0.75) if k % 50 == 0 else (('#e39a6a', 0.45) if k % 10 == 0 else ('#f4cdb4', 0.18))
        else:      # faint grid, screen only
            sty = lambda k: ('#f2b48f', 0.5) if k % 10 == 0 else ('#fbe3d4', 0.2)
        for u in range(W * 10 + 1):
            c, w = sty(u); segs.append((P(u / 10, 0), P(u / 10, H))); cols.append(c); wids.append(w)
        for v in range(H * 10 + 1):
            c, w = sty(v); segs.append((P(0, v / 10), P(W, v / 10))); cols.append(c); wids.append(w)
        ax.add_collection(LineCollection(segs, colors=cols, linewidths=wids, capstyle='projecting', zorder=0))
    # axes
    a, b = P(0, oy), P(W, oy); ax.plot([a[0], b[0]], [a[1], b[1]], color='black', lw=0.9)
    a, b = P(ox, 0), P(ox, H); ax.plot([a[0], b[0]], [a[1], b[1]], color='black', lw=0.9)
    # numbers on every Nth cm line
    ex, ey = max(1, int(spec.get('xlabels_every', 1))), max(1, int(spec.get('ylabels_every', 1)))
    for k in range(0, int(W - ox) + 1, ex):
        text(ax, P, ox + k, oy - 0.45, fmt(x0 + k * xs, xs), 8, rot=rot)
    for k in range(0, int(H - oy) + 1, ey):
        if k == 0:
            continue
        text(ax, P, ox - 0.2, oy + k, fmt(y0 + k * ys, ys), 8, ha='right', rot=rot)
    text(ax, P, W - 0.1, oy - 1.05, spec.get('xlabel', 'x'), 10, ha='right', rot=rot, weight='bold')
    text(ax, P, ox + 0.2, H - 0.35, spec.get('ylabel', 'y'), 10, ha='left', rot=rot, weight='bold')
    # data
    xsd, ysd = spec.get('x', []), spec.get('y', [])
    pts = [(U(x), V(y)) for x, y in zip(xsd, ysd)]
    line = spec.get('line', 'straight')
    path = [(U(x), V(y)) for x, y in spec['curve']] if spec.get('curve') else (smooth_path(pts) if line == 'smooth' else pts)
    if line != 'none' and len(path) > 1:
        q = [P(u, v) for u, v in path]
        ax.plot([p[0] for p in q], [p[1] for p in q], color=spec.get('line_color', '#1f4e79'), lw=spec.get('line_width', 0.9), solid_joinstyle='round')
    more = [(m, [(U(x), V(y)) for x, y in zip(m['x'], m['y'])]) for m in spec.get('series') or []]
    for m, at in more:
        way = [(U(x), V(y)) for x, y in m['curve']] if m.get('curve') else (smooth_path(at) if m.get('line') == 'smooth' else at)
        if m.get('line') != 'none' and len(way) > 1:
            q = [P(u, v) for u, v in way]
            ax.plot([p[0] for p in q], [p[1] for p in q], color=m.get('line_color', '#444'), lw=spec.get('line_width', 0.9), solid_joinstyle='round')
    for sg in spec.get('segments', []):   # dashed guide lines in data units: [x1, y1, x2, y2, (color)]
        a, b = P(U(sg[0]), V(sg[1])), P(U(sg[2]), V(sg[3]))
        col = sg[4] if len(sg) > 4 else '#444'
        ax.plot([a[0], b[0]], [a[1], b[1]], color=col, lw=0.5 if col == '#444' else 0.8, ls=(0, (3, 2)), zorder=3)
    for t in spec.get('texts', []):                    # [x, y, "text", "left"|"right"|"center", (color)]
        text(ax, P, U(t[0]), V(t[1]), t[2], 7.5, ha=(t[3] if len(t) > 3 else 'left'), rot=rot, color=(t[4] if len(t) > 4 else '#111'),
             weight='bold' if len(t) > 4 else 'normal')
    b = spec.get('box')   # white box inside the grid: {"u": cm from left, "v": top in cm from bottom, "w": width cm, "lines": [...], "bold": n,
                          # "keys": [[line number, colour, mark], ...] a mark before a line, to say which series it names}
    if b and b.get('lines') is not None:
        lh = b.get('line_h', 0.42); hgt = lh * len(b['lines']) + 0.3
        (xa, ya), (xb, yb) = P(b['u'], b['v']), P(b['u'] + b['w'], b['v'] - hgt)
        ax.add_patch(Rectangle((min(xa, xb), min(ya, yb)), abs(xb - xa), abs(yb - ya), facecolor='white', edgecolor='#333', lw=0.5, zorder=4))
        keys = {k[0]: k[1:] for k in b.get('keys', [])}
        for i, (colour, mark) in keys.items():
            (x1, y1), (x2, y2), (xm, ym) = (P(b['u'] + d, b['v'] - 0.33 - i * lh) for d in (0.15, 0.85, 0.5))
            ax.plot([x1, x2], [y1, y2], color=colour, lw=0.9, zorder=5)
            ax.plot([xm], [ym], marker=mark, ms=3.2, mfc='white', mec=colour, mew=0.7, zorder=6)
        for i, line_txt in enumerate(b['lines']):
            text(ax, P, b['u'] + (1.0 if i in keys else 0.15), b['v'] - 0.33 - i * lh, line_txt, b.get('size', 7.5), ha='left', rot=rot, zorder=6,
                 weight='bold' if i < b.get('bold', 1) else 'normal')
    # tables inside the grid, e.g. the readings:
    # {"u": cm from left, "v": top in cm from bottom, "cols": [width cm, ...], "rows": [[cell, ...], ...],
    #  "header": n header rows (bold), "group": a thicker line every n columns, "title": optional, "line_h", "size"}
    for tb in spec.get('tables', []):
        lh, cw, rows = tb.get('line_h', 0.42), tb['cols'], tb['rows']
        tw, th = sum(cw), (lh if tb.get('title') else 0)
        top = tb['v']; y0 = top - th - 0.08; y1 = y0 - lh * len(rows)
        (xa, ya), (xb, yb) = P(tb['u'], top), P(tb['u'] + tw, y1 - 0.08)
        ax.add_patch(Rectangle((min(xa, xb), min(ya, yb)), abs(xb - xa), abs(yb - ya), facecolor='white', edgecolor='#333', lw=0.5, zorder=4))
        if tb.get('title'):
            text(ax, P, tb['u'] + 0.15, top - 0.3, tb['title'], tb.get('size', 7.3), ha='left', rot=rot, zorder=6, weight='bold')
        seg = lambda u1, v1, u2, v2, w: ax.plot(*zip(P(u1, v1), P(u2, v2)), color='#333', lw=w, zorder=5)
        nh, grp = tb.get('header', 1), tb.get('group', 0)
        seg(tb['u'], y0, tb['u'] + tw, y0, 0.4)
        seg(tb['u'], y0 - nh * lh, tb['u'] + tw, y0 - nh * lh, 0.4)
        u = tb['u']
        for j, w in enumerate(cw[:-1]):
            u += w
            seg(u, y0, u, y1, 0.6 if grp and (j + 1) % grp == 0 else 0.25)
        for i, row in enumerate(rows):
            u = tb['u']
            for j, cell in enumerate(row):
                if cell not in (None, ''):
                    text(ax, P, u + cw[j] / 2, y0 - (i + 0.5) * lh, str(cell), tb.get('size', 7.3), rot=rot, zorder=6,
                         weight='bold' if i < nh else 'normal')
                u += cw[j]
    for m, at in more:
        for u, v in at:
            x, y = P(u, v)
            ax.plot([x], [y], marker=m.get('marker', 'o'), ms=3.2, mfc='white', mec=m.get('marker_color', '#444'), mew=0.7, zorder=5)
    for (u, v), yv in zip(pts, ysd):
        x, y = P(u, v)
        if spec.get('marker') in ('o', 's', '^', 'D'):   # open marks, as MATLAB has them
            ax.plot([x], [y], marker=spec['marker'], ms=3.2, mfc='white', mec=spec.get('marker_color', '#A2142F'), mew=0.7, zorder=5)
        else:
            ax.plot([x - 1.2, x + 1.2], [y - 1.2, y + 1.2], color='#c00000', lw=0.7)
            ax.plot([x - 1.2, x + 1.2], [y + 1.2, y - 1.2], color='#c00000', lw=0.7)
        if spec.get('point_values'):
            text(ax, P, u + 0.15, v + 0.3, fmt(yv, ys), 6.5, ha='left', rot=rot, color='#c00000')
    if spec.get('title'):
        text(ax, P, 0, H + 0.4, spec['title'], 10, ha='left', rot=rot, weight='bold')
    if spec.get('note'):
        text(ax, P, 0, -0.5, spec['note'], 7.5, ha='left', rot=rot, color='#333')
    every = [*zip(zip(xsd, ysd), pts), *(q for m, at in more for q in zip(zip(m['x'], m['y']), at))]
    bad = [(x, y) for (x, y), (u, v) in every if not (-1e-6 <= u <= W + 1e-6 and -1e-6 <= v <= H + 1e-6)]
    return fig, bad


def plot(spec, out, preview=False, settings=None):
    fig, bad = build_figure(spec, preview=preview, settings=settings)
    fig.savefig(out)
    plt.close(fig)
    return out, bad


def render_png_bytes(spec, preview=True, dpi=115, settings=None):
    """The sheet as a PNG in memory."""
    fig, bad = build_figure(spec, preview=preview, settings=settings)
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=dpi, facecolor='white')
    plt.close(fig)
    return buf.getvalue(), bad


def plot_multi_pdf(specs, out, preview=False, settings=None):
    """Several graphs, one sheet each, in one PDF."""
    all_bad = []
    with PdfPages(out) as pdf:
        for idx, sp in enumerate(specs):
            fig, bad = build_figure(sp, preview=preview, settings=settings)
            pdf.savefig(fig)
            plt.close(fig)
            if bad:
                all_bad.append((idx, bad))
    return out, all_bad


TABLES = ('.csv', '.tsv', '.txt', '.xlsx')


NEEDED = ('x', 'y', 'x0', 'xstep', 'y0', 'ystep')


def from_table(path, analysis='none', peak_from=0.0, landscape=False, real_paper=False, settings=None, columns=None,
               background=None, xlabel='', ylabel=''):
    """The graph of a table of readings, with a scale that fills the sheet: (spec, what was worked out, what to be warned of).
    columns: which is x and which is y; more than two: x, then several y on one sheet."""
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import graph_paper_core as core
    name, warn, several = Path(path).name, [], columns is not None and len(columns) > 2
    if several and analysis != 'none':
        raise ValueError('--analysis works on one series: give it two columns, such as --columns 1,3')
    if background and analysis != 'photo_peak':
        raise ValueError('--background goes with --analysis photo_peak')
    read = [core.load_xy(path, (columns[0], c)) for c in columns[1:]] if columns else [core.load_xy(path)]
    t = read[0]
    for r, c in zip(read, columns[1:] if columns else (2,)):
        if len(r['x']) < 2:
            raise ValueError(f'{name}: fewer than two readings in columns {columns[0] if columns else 1} and {c} (they must be numbers, x then y)')
    if analysis == 'photo_peak' and peak_from > max(t['x']):
        raise ValueError(f'{name}: no reading above --peak-from {peak_from:g}; the largest x is {max(t["x"]):g}')
    if t['columns'] > 2 and columns is None:
        warn.append(f"the table has {t['columns']} columns of numbers, and only the first two were drawn: \"{t['ylabel'] or 'column 2'}\" against "
                    f"\"{t['xlabel'] or 'column 1'}\". For others: --columns 2,3")
    for c, said in t['passed']:
        warn.append(f'column {c} ("{said}") is not numbers and was passed over')
    for r, c in zip(read, columns[1:] if columns else (2,)):
        if r['left']:
            warn.append(f"{r['left']} line(s) of the table are not two numbers and were left out" if len(read) == 1 else
                        f"column {c} (\"{r['ylabel'] or c}\"): {r['left']} line(s) with no number in it, and drawn without them")
    if several and not ylabel:
        warn.append('several series and no title for their axis: say what they all are, such as --ylabel "C/R"')
    fig = {**core.default_figure_model(1), 'x': t['x'], 'y': t['y'], 'xlabel': xlabel or t['xlabel'] or 'x', 'ylabel': ylabel or ('y' if several else t['ylabel'] or 'y'),
           'background': background, 'series_name': t['ylabel'] or f'column {columns[1]}' if several else '',
           'more': [{'x': r['x'], 'y': r['y'], 'name': r['ylabel'] or f'column {c}'} for r, c in zip(read[1:], (columns or ())[2:])],
           'analysis_type': analysis, 'peak_x_min': peak_from, 'curve_mode': 'matlab' if analysis == 'photo_peak' else 'straight',
           'landscape': landscape, 'grid_mode': 'paper' if real_paper else 'print', 'title_lines': ['Fig. (1)', Path(path).stem],
           'box_mode': 'auto' if analysis != 'none' or several else 'hidden'}
    spec, result = core.build_graph_spec(fig, settings or load_settings())
    if analysis != 'none' and not result['ok']:
        start = core.peak_can_start(t['x'], t['y']) if result.get('why') == 'half' else None
        warn.append(result['error'] if start is None else 'the highest reading is not a photopeak: it does not fall to half on both sides. '
                    f'If the peak is further along, say from where: --peak-from {start:g}')
    return spec, result, warn


def column_numbers(text):
    try:
        c = tuple(int(v) for v in text.split(','))
    except ValueError:
        c = ()
    if not 2 <= len(c) <= 5 or min(c) < 1 or len(set(c)) < len(c):
        raise argparse.ArgumentTypeError('different column numbers, x then y, such as 2,3; or x and up to four y, such as 1,2,3,4')
    return c


def two_numbers(text):
    try:
        a, b = (float(v) for v in text.split(','))
    except ValueError:
        raise argparse.ArgumentTypeError('two x, one on each side of the peak, such as 1.7,2.3') from None
    return a, b


def read_spec(path):
    """The graph in a .json file. A problem in it is said in words."""
    name = Path(path).name
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except ValueError as e:                                # broken JSON, or bytes that are not text at all
        raise ValueError(f'{name} is not a graph spec: {e}') from None


def main():
    """Run, and say what went wrong in one line instead of a page of Python."""
    try:
        run()
    except PermissionError as e:
        sys.exit(f'ERROR: {e.filename} is open in another program: close it and try again')
    except FileNotFoundError as e:
        sys.exit(f'ERROR: there is no file {e.filename}')
    except (OSError, ValueError, zipfile.BadZipFile) as e:
        sys.exit(f'ERROR: {e}')


def run():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')          # the steps have \u03c3 and \u2212 in them, which an old console cannot print
    ap = argparse.ArgumentParser(description='Lab graphs at true scale on A4 graph paper: 1 cm in the file is 1 cm on the sheet.')
    ap.add_argument('spec', nargs='?', help='a table of readings (.csv .tsv .txt .xlsx) or a graph spec (.json)')
    ap.add_argument('--analysis', default='none', choices=['none', 'photo_peak', 'linear_fit'], help='for a table: what to work out and draw')
    ap.add_argument('--peak-from', type=float, default=0.0, help='for a table: look for the photopeak above this x')
    ap.add_argument('--columns', type=column_numbers, default=None, metavar='X,Y', help='for a table: which columns are x and y, such as 2,3 (default 1,2); more y for several series: 1,2,3,4')
    ap.add_argument('--background', type=two_numbers, default=None, metavar='X1,X2', help='with photo_peak: subtract the straight line between the readings at these two x')
    ap.add_argument('--xlabel', default='', help='for a table: the title of the x axis, instead of its own')
    ap.add_argument('--ylabel', default='', help='for a table: the title of the y axis, instead of its own')
    ap.add_argument('--landscape', action='store_true', help='for a table: x along the long side of the sheet')
    ap.add_argument('--real-paper', action='store_true', help='for a table: print no grid, the sheet has one')
    ap.add_argument('--calibrate', action='store_true', help='the page that finds how far your printer is off')
    ap.add_argument('--out', default='', help='the PDF to write')
    ap.add_argument('--settings', default='', help='another settings.json (another paper, another printer)')
    ap.add_argument('--preview', action='store_true', help='a faint grid, to look at on the screen only')
    ap.add_argument('--multi-pdf', default='', help='Path to JSON list of specs to export into --out multi-page PDF')
    a = ap.parse_args()
    cfg_settings = load_settings(a.settings) if a.settings else None
    if a.multi_pdf:
        specs = read_spec(a.multi_pdf)
        out_p = a.out or str(Path(a.multi_pdf).with_suffix('.pdf'))
        out, all_bad = plot_multi_pdf(specs, out_p, preview=a.preview, settings=cfg_settings)
        print(out)
        if all_bad:
            print('WARNING: points outside the grid:', all_bad)
        return
    if a.calibrate or not a.spec:
        out_p = a.out or os.path.join(HERE, 'calibration.pdf')
        print(calibrate(out_p, settings=cfg_settings))
        return
    base = os.path.splitext(a.spec)[0]
    if a.spec.lower().endswith(TABLES):
        spec, result, warn = from_table(a.spec, a.analysis, a.peak_from, a.landscape, a.real_paper, cfg_settings, a.columns, a.background, a.xlabel, a.ylabel)
        warn += filter(None, [arabic_trouble(spec)])
        out, bad = plot(spec, a.out or (base + (' - preview.pdf' if a.preview else '.pdf')), a.preview, settings=cfg_settings)
        recipe = f'{os.path.splitext(out)[0]} - graph.json'
        Path(recipe).write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding='utf-8')
        print(out, recipe, spec['note'], sep='\n')
        if a.analysis != 'none' and result['ok']:
            print(result['steps_text'])
        for w in warn:
            print('WARNING:', w)
        if bad:
            print('WARNING: points outside the grid:', bad)
        return
    if not a.spec.lower().endswith('.json'):
        raise ValueError(f'{Path(a.spec).name}: a table (.csv, .tsv, .txt, .xlsx) or a graph spec (.json) is needed. From Excel or WPS: Save As, then .xlsx or CSV')
    spec = read_spec(a.spec)
    if not isinstance(spec, dict) or not (spec.get('panels') if spec.get('mode') == 'figure' else all(k in spec for k in NEEDED)):
        raise ValueError(f'{Path(a.spec).name} is not a whole graph spec: it needs {", ".join(NEEDED)}, or "mode": "figure" with "panels"')
    if spec.get('mode') == 'figure':            # the digital-figure mode (figure_mode.py); paper specs are unchanged
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        import figure_mode
        if arabic_trouble(spec):
            print('WARNING:', arabic_trouble(spec))
        files, _ = figure_mode.figure(spec, os.path.splitext(a.out)[0] if a.out else base)
        print('\n'.join(files))
        return
    out_p = a.out or (base + (' - preview.pdf' if a.preview else '.pdf'))
    out, bad = plot(spec, out_p, a.preview, settings=cfg_settings)
    print(out)
    if arabic_trouble(spec):
        print('WARNING:', arabic_trouble(spec))
    if bad:
        print('WARNING: points outside the grid (change x0/y0/steps/origin):', bad)


if __name__ == '__main__':
    main()
