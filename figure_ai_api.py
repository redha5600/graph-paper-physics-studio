"""Headless AI CLI/JSON Bridge for Digital Report Figures (figure_ai_api.py).

Any AI assistant or script can inspect the exact
schema or generate publication-grade PNG/PDF/results.json figures in one command:

    py -3 figure_ai_api.py --schema
    py -3 figure_ai_api.py --spec spec.json --out out/my_plot
    py -3 figure_ai_api.py --input readings.xlsx --out out/my_plot --kind points --fit linear --width 168 --height 75
    type spec.json | py -3 figure_ai_api.py --stdin --out out/my_plot
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

SCHEMA_DOC: Dict[str, Any] = {
    "mode": "figure",
    "width_mm": 168,
    "height_mm": 70,
    "dpi": 300,
    "palette": "matlab | vibrant | classic | mono",
    "rc": {"axes.grid": True, "font.size": 9.5},
    "formats": ["png", "pdf"],
    "widths": [1, 1],
    "panels": [
        {
            "label": "(a)",
            "title": "Optional panel title (LaTeX mathtext allowed: $E = h\\nu$)",
            "xlabel": "X label ($10^3/T$ ($\\mathrm{K}^{-1}$))",
            "ylabel": "Y label ($\\ln\\sigma$)",
            "xlim": [0, 10],
            "ylim": [0, 100],
            "xlog": False,
            "ylog": False,
            "legend": "best | upper right | upper left | lower right | lower left | false",
            "series": [
                {
                    "x": [1, 2, 3],
                    "y": [10, 20, 30],
                    "kind": "points | line+points | line | bars | sticks",
                    "marker": "o | s | ^ | D | + | x | * | v",
                    "open": True,
                    "size": 4.5,
                    "width": 1.3,
                    "color": 0,
                    "label": "Series A",
                    "peak": {"from": 1.5, "bar": True},
                }
            ],
            "fits": [
                {
                    "x": [1, 2, 3],
                    "y": [10, 20, 30],
                    "kind": "linear | exp_inv",
                    "use": [True, True, True],
                    "color": 1,
                    "label": "fit: slope = {slope:.4g}, $R^2$ = {r2:.4f}",
                }
            ],
            "hist": [{"values": [600, 610, 620], "k": 5, "draw": "bars | points | wn", "gaussian": {"color": 1}}],
            "spans": [{"x1": 1.0, "x2": 2.0, "text": "plateau", "ty": 15}],
            "vlines": [{"x": 2.0, "text": "Peak", "ty": 5}],
            "hlines": [{"y": 10.0}],
            "top_axis": {"c": 1239.84, "label": "Photon energy (eV)"},
        }
    ],
}


def build_ai_prompt(
    current_spec: Optional[Dict[str, Any]] = None,
    columns: Optional[List[str]] = None,
    row_count: int = 0,
    lang: str = "ar",
) -> str:
    """Build a ready-to-paste prompt explaining the exact schema, LaTeX rules, and CLI bridge to any AI."""
    script_path = Path(__file__).resolve()
    cols_txt = ", ".join(columns) if columns else "(paste your columns or Excel/CSV numbers)"
    en = str(lang).lower().startswith("en")
    schema_s = json.dumps(SCHEMA_DOC, ensure_ascii=False, indent=2)
    cur_hint = ""
    if current_spec:
        slim = {
            "width_mm": current_spec.get("width_mm", 168),
            "height_mm": current_spec.get("height_mm", 70),
            "palette": current_spec.get("palette", "matlab"),
            "panels": len(current_spec.get("panels", [])),
        }
        cur_hint = json.dumps(slim, ensure_ascii=False)

    if en:
        return (
            "You are generating a publication-grade digital plot specification for my Graph Paper Studio (figure_mode.py).\n"
            f"- Available data columns: {cols_txt} ({row_count} rows).\n"
            + (f"- Current figure settings: {cur_hint}\n" if cur_hint else "")
            + "- Use Matplotlib STIX LaTeX mathtext inside labels/titles/legends (e.g. `$10^3/T\\ (\\mathrm{K}^{-1})$`, `$\\bar{x}$`, `$R^2$`). Arabic labels work with matplotlib 3.11 or newer; do not mix Arabic and `$...$` in one label.\n"
            "- Return ONLY a valid JSON object matching this exact schema (with `\"mode\": \"figure\"`), OR run the CLI directly:\n"
            f"  py -3 \"{script_path}\" --spec spec.json --out out_base\n\n"
            "Schema:\n```json\n" + schema_s + "\n```\n\n"
            "My plot request: [describe axes, scatter/line style, fit, peak FWHM, size in mm, and multi-panel layout here]"
        )
    return (
        "أنت تولّد مواصفة رسم علمي رقمي (JSON) لبرنامج الرسام البياني الخاص بي (figure_mode.py).\n"
        f"- الأعمدة المتوفرة في بياناتي: {cols_txt} ({row_count} صفاً).\n"
        + (f"- إعدادات الرسم الحالية: {cur_hint}\n" if cur_hint else "")
        + "- استخدم صيغ LaTeX المدعومة في Matplotlib STIX داخل العناوين والمحاور ووسيلة الإيضاح (مثل `$10^3/T\\ (\\mathrm{K}^{-1})$` و`$\\bar{x}$` و`$R^2$`). العناوين العربية تعمل مع matplotlib 3.11 أو أحدث، ولا تجمع العربية و`$...$` في نص واحد.\n"
        "- أعد لي كائن JSON صالحاً فقط يطابق المخطط التالي (مع `\"mode\": \"figure\"`)، أو شغّل الأداة مباشرةً:\n"
        f"  py -3 \"{script_path}\" --spec spec.json --out out_base\n\n"
        "المخطط:\n```json\n" + schema_s + "\n```\n\n"
        "وصف الرسم المطلوب: [اكتب هنا شكل النقاط، الخطوط، المطابقة الخطية/الأسية، القمة FWHM، والحجم بالملليمتر]"
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="Headless AI JSON/CLI bridge for figure_mode.py")
    ap.add_argument("--schema", action="store_true", help="Print JSON schema for AI agents and exit")
    ap.add_argument("--spec", default="", help="Path to a mode='figure' JSON spec")
    ap.add_argument("--stdin", action="store_true", help="Read JSON spec from stdin")
    ap.add_argument("--input", default="", help="Optional .csv / .tsv / .xlsx data file")
    ap.add_argument("--out", default="", help="Output base path (without extension)")
    ap.add_argument("--kind", default="points", choices=["points", "line+points", "line", "bars", "sticks"])
    ap.add_argument("--marker", default="o")
    ap.add_argument("--width", type=float, default=168.0)
    ap.add_argument("--height", type=float, default=70.0)
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--palette", default="matlab", choices=["matlab", "vibrant", "classic", "mono"])
    ap.add_argument("--xlabel", default="")
    ap.add_argument("--ylabel", default="")
    ap.add_argument("--title", default="")
    ap.add_argument("--fit", default="none", choices=["none", "linear", "exp_inv"])
    ap.add_argument("--xlog", action="store_true")
    ap.add_argument("--ylog", action="store_true")
    ap.add_argument("--peak-from", type=float, default=None)
    args = ap.parse_args()

    if args.schema:
        print(json.dumps({"ok": True, "schema": SCHEMA_DOC}, ensure_ascii=False, indent=2))
        return 0

    import figure_mode as fm

    warn = []
    try:
        if args.stdin:
            spec = json.loads(sys.stdin.read())
            base = args.out or str(TOOL_DIR / "ai_figure_out")
        elif args.spec:
            sp = Path(args.spec)
            spec = json.loads(sp.read_text(encoding="utf-8-sig"))
            base = args.out or str(sp.with_suffix(""))
        elif args.input:
            ip = Path(args.input)
            rows = fm.read_table_rows(ip)
            shape = fm.table_shape(rows)
            warn = [f'column {c} ("{said}") is not numbers and was passed over' for c, said in shape["words"]]
            if shape["left"]:
                warn.append(f"{shape['left']} line(s) of the table are not numbers and were left out")
            spec = fm.rows_to_figure_spec(
                rows,
                xlabel=args.xlabel,
                ylabel=args.ylabel,
                title=args.title,
                width_mm=args.width,
                height_mm=args.height,
                dpi=args.dpi,
                kind=args.kind,
                marker=args.marker,
                palette=args.palette,
                xlog=args.xlog,
                ylog=args.ylog,
                fit_kind=args.fit,
                peak_from=args.peak_from,
            )
            base = args.out or str(ip.with_name(f"{ip.stem} - digital"))
            Path(f"{base}.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
        else:
            print(json.dumps({"ok": False, "error": "Provide --schema, --spec, --stdin, or --input."}))
            return 2

        if spec.get("mode") != "figure":
            spec["mode"] = "figure"
        files, res = fm.figure(spec, base)
        said = {"ok": True, "files": files, "results": res}
        if warn:
            said["warning"] = "; ".join(warn)
        print(json.dumps(said, ensure_ascii=False, default=float))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
