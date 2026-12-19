"""Print a graph directly onto a real sheet of A4 graph paper (no grid is printed: the paper has it).

Usage (from this folder):
  py graph_on_paper.py --calibrate              -> معايرة.pdf  (print it once on plain paper, then on graph paper)
  py graph_on_paper.py spec.json                -> <spec name>.pdf  (print at 100%, Actual size)
  py graph_on_paper.py spec.json --preview      -> same, plus a faint grid, for checking on screen only

settings.json  (measured on YOUR graph paper, in mm):
  grid_left_mm / grid_top_mm : distance from the sheet's left / top edge to the grid's outer left / top line
  grid_w_cm / grid_h_cm      : grid size in cm (18 x 27 cm standard sheet)
  shift_x_mm / shift_y_mm    : printer correction found with the calibration page (+x = move print right, +y = move down)

spec.json (same meaning as course-builder copysheet.plot):
  x, y            : data lists
  xlabel, ylabel  : axis titles (e.g. "V (volt)", "Counts")
  x0, xstep       : x value at the origin, x units per 1 cm
  y0, ystep       : y value at the origin, y units per 1 cm
  ox, oy          : origin position in cm from the grid's left / bottom line (default 2, 2)
  landscape       : true = x axis along the long side of the paper (turn the sheet 90 deg clockwise to read it)
  line            : "straight" | "smooth" | "none"
  curve           : optional [[x, y], ...] drawn as a line instead of joining the points
  xlabels_every, ylabels_every : print a number every N cm (default 1)
  point_values    : true = write each y value beside its point
  title, note     : optional text above / below the grid
  grid            : "print" = draw a full graph-paper grid (mm / cm / 5 cm) for printing on plain white paper
  marker          : "o" = MATLAB-like open circles (default: red crosses); marker_color, line_color, line_width
  segments        : optional [[x1, y1, x2, y2], ...] dashed guide lines (data units)
  texts           : optional [[x, y, "text", "left"|"right"|"center"], ...] labels (data units)
"""
import io
import json, sys, os, argparse
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.collections import LineCollection
from matplotlib.patches import Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
A4W, A4H = 210.0, 297.0
FONT = {'family': 'serif', 'serif': ['Times New Roman', 'STIXGeneral', 'DejaVu Serif']}
plt.rc('font', **FONT)
plt.rc('mathtext', fontset='stix')

DEFAULT_SETTINGS = {
    'grid_left_mm': 15.0,
    'grid_top_mm': 13.5,
    'grid_w_cm': 18,
    'grid_h_cm': 27,
    'shift_x_mm': 0.0,
    'shift_y_mm': 0.0,
}


def settings_file_path() -> Path:
    """Resolve portable settings path inside عمل/user_data if present, else beside graph_on_paper.py."""
    here = Path(HERE)
    for anc in here.parents:
        ud = anc / 'user_data'
        if ud.is_dir():
            return ud / 'graph_paper_settings.json'
    return here / 'settings.json'


def load_settings(settings_path=None):
    s = dict(DEFAULT_SETTINGS)
    local_p = Path(HERE) / 'settings.json'
    if local_p.is_file():
        try:
            s.update(json.loads(local_p.read_text(encoding='utf-8')))
        except Exception:
            pass
    p = Path(settings_path) if settings_path else settings_file_path()
    if p.is_file():
        try:
            s.update(json.loads(p.read_text(encoding='utf-8')))
        except Exception:
            pass
    return s


def save_settings(new_settings: dict, settings_path=None) -> Path:
    s = load_settings(settings_path)
    for k in DEFAULT_SETTINGS:
        if k in new_settings:
            s[k] = new_settings[k]
    p = Path(settings_path) if settings_path else settings_file_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding='utf-8')
    return p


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
    # Fixed 10 Dec 2026: y used to grow to the right, a mirror image (y fell as you read); nothing had used it yet.
    return (lambda u, v: (L + (W - v) * 10, T + (H - u) * 10)), H, W, 90


def text(ax, P, u, v, s, size=9, ha='center', va='center', rot=0, **kw):
    x, y = P(u, v)
    ax.text(x, y, s, fontsize=size, ha=ha, va=va, rotation=rot, rotation_mode='anchor', **kw)


def calibrate(out):
    s = load_settings()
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


def fmt(v):
    v = round(v, 6)
    return f'{v:g}'


def build_figure(spec, preview=False, settings=None):
    """Build exact 210x297 mm A4 Matplotlib figure for spec; returns (fig, out_of_grid_points)."""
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
        buckets = {}
        if full:   # mm, cm, 5 cm lines standard millimeter graph paper
            sty = lambda k: ('#d2753d', 0.75) if k % 50 == 0 else (('#e39a6a', 0.45) if k % 10 == 0 else ('#f4cdb4', 0.18))
        else:      # faint grid, screen only
            sty = lambda k: ('#f2b48f', 0.5) if k % 10 == 0 else ('#fbe3d4', 0.2)
        for u in range(W * 10 + 1):
            a, b = P(u / 10, 0), P(u / 10, H); key = sty(u)
            buckets.setdefault(key, []).append((a, b))
        for v in range(H * 10 + 1):
            a, b = P(0, v / 10), P(W, v / 10); key = sty(v)
            buckets.setdefault(key, []).append((a, b))
        for (c, w), segs in buckets.items():
            ax.add_collection(LineCollection(segs, colors=c, linewidths=w, zorder=0))
    # axes
    a, b = P(0, oy), P(W, oy); ax.plot([a[0], b[0]], [a[1], b[1]], color='black', lw=0.9)
    a, b = P(ox, 0), P(ox, H); ax.plot([a[0], b[0]], [a[1], b[1]], color='black', lw=0.9)
    # numbers on every Nth cm line
    ex, ey = max(1, int(spec.get('xlabels_every', 1))), max(1, int(spec.get('ylabels_every', 1)))
    for k in range(0, int(W - ox) + 1, ex):
        text(ax, P, ox + k, oy - 0.45, fmt(x0 + k * xs), 8, rot=rot)
    for k in range(0, int(H - oy) + 1, ey):
        if k == 0:
            continue
        text(ax, P, ox - 0.2, oy + k, fmt(y0 + k * ys), 8, ha='right', rot=rot)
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
    for sg in spec.get('segments', []):   # dashed guide lines in data units: [x1, y1, x2, y2, (color)]
        a, b = P(U(sg[0]), V(sg[1])), P(U(sg[2]), V(sg[3]))
        col = sg[4] if len(sg) > 4 else '#444'
        ax.plot([a[0], b[0]], [a[1], b[1]], color=col, lw=0.5 if col == '#444' else 0.8, ls=(0, (3, 2)), zorder=3)
    for t in spec.get('texts', []):                    # [x, y, "text", "left"|"right"|"center", (color)]
        text(ax, P, U(t[0]), V(t[1]), t[2], 7.5, ha=(t[3] if len(t) > 3 else 'left'), rot=rot, color=(t[4] if len(t) > 4 else '#111'),
             weight='bold' if len(t) > 4 else 'normal')
    b = spec.get('box')   # white box inside the grid: {"u": cm from left, "v": top in cm from bottom, "w": width cm, "lines": [...], "bold": n}
    if b and b.get('lines') is not None:
        lh = b.get('line_h', 0.42); hgt = lh * len(b['lines']) + 0.3
        (xa, ya), (xb, yb) = P(b['u'], b['v']), P(b['u'] + b['w'], b['v'] - hgt)
        ax.add_patch(Rectangle((min(xa, xb), min(ya, yb)), abs(xb - xa), abs(yb - ya), facecolor='white', edgecolor='#333', lw=0.5, zorder=4))
        for i, line_txt in enumerate(b['lines']):
            text(ax, P, b['u'] + 0.15, b['v'] - 0.33 - i * lh, line_txt, b.get('size', 7.5), ha='left', rot=rot, zorder=6,
                 weight='bold' if i < b.get('bold', 1) else 'normal')
    # Optional readings tables inside the grid (Exp 8 style)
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
    for (u, v), yv in zip(pts, ysd):
        x, y = P(u, v)
        if spec.get('marker') == 'o':   # MATLAB-like open circles
            ax.plot([x], [y], marker='o', ms=3.2, mfc='white', mec=spec.get('marker_color', '#A2142F'), mew=0.7, zorder=5)
        else:
            ax.plot([x - 1.2, x + 1.2], [y - 1.2, y + 1.2], color='#c00000', lw=0.7)
            ax.plot([x - 1.2, x + 1.2], [y + 1.2, y - 1.2], color='#c00000', lw=0.7)
        if spec.get('point_values'):
            text(ax, P, u + 0.15, v + 0.3, fmt(yv), 6.5, ha='left', rot=rot, color='#c00000')
    if spec.get('title'):
        text(ax, P, 0, H + 0.4, spec['title'], 10, ha='left', rot=rot, weight='bold')
    if spec.get('note'):
        text(ax, P, 0, -0.5, spec['note'], 7.5, ha='left', rot=rot, color='#333')
    bad = [(x, y) for (x, y), (u, v) in zip(zip(xsd, ysd), pts) if not (-1e-6 <= u <= W + 1e-6 and -1e-6 <= v <= H + 1e-6)]
    return fig, bad


def plot(spec, out, preview=False, settings=None):
    fig, bad = build_figure(spec, preview=preview, settings=settings)
    fig.savefig(out)
    plt.close(fig)
    return out, bad


def render_png_bytes(spec, preview=True, dpi=115, settings=None):
    """Render live A4 preview to PNG bytes in memory without touching disk."""
    fig, bad = build_figure(spec, preview=preview, settings=settings)
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=dpi, facecolor='white')
    plt.close(fig)
    return buf.getvalue(), bad


def plot_multi_pdf(specs, out, preview=False, settings=None):
    """Export multiple graph specs sequentially into a single multi-page A4 PDF."""
    all_bad = []
    with PdfPages(out) as pdf:
        for idx, sp in enumerate(specs):
            fig, bad = build_figure(sp, preview=preview, settings=settings)
            pdf.savefig(fig)
            plt.close(fig)
            if bad:
                all_bad.append((idx, bad))
    return out, all_bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('spec', nargs='?')
    ap.add_argument('--calibrate', action='store_true')
    ap.add_argument('--out', default='')
    ap.add_argument('--preview', action='store_true')
    ap.add_argument('--multi-pdf', default='', help='Path to JSON list of specs to export into --out multi-page PDF')
    a = ap.parse_args()
    if a.multi_pdf:
        specs = json.loads(Path(a.multi_pdf).read_text(encoding='utf-8'))
        out_p = a.out or str(Path(a.multi_pdf).with_suffix('.pdf'))
        out, all_bad = plot_multi_pdf(specs, out_p, preview=a.preview)
        print(out)
        if all_bad:
            print('WARNING: points outside the grid:', all_bad)
        return
    if a.calibrate or not a.spec:
        out_p = a.out or os.path.join(HERE, 'معايرة.pdf')
        print(calibrate(out_p))
        return
    spec = json.load(open(a.spec, encoding='utf-8'))
    base = os.path.splitext(a.spec)[0]
    if spec.get('mode') == 'figure':
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        import figure_mode
        files, _ = figure_mode.figure(spec, base)
        print('\n'.join(files))
        return
    out_p = a.out or (base + (' - معاينة.pdf' if a.preview else '.pdf'))
    out, bad = plot(spec, out_p, a.preview)
    print(out)
    if bad:
        print('WARNING: points outside the grid (change x0/y0/steps/origin):', bad)


if __name__ == '__main__':
    main()
