"""Engineering drawings for Saltback Rev B: one A3 sheet per printed part, a drilling template for the junction box and an
assembly sheet with the parts list.

    python device/cad/drawings_b.py              (run from the saltback folder, after node_b.py)

Views are true hidden-line projections of the same solids node_b.py exports (OpenCASCADE HLR), drawn third-angle at a
standard scale, with overall dimensions, hole callouts, a title block and an isometric view. Writes device/drawings/:
one SVG per sheet, index.html (all sheets, prints on A3 landscape) and saltback-drawings-rev-b.pdf (made with Playwright
if it is installed).
"""
import json
import math
import sys
from datetime import date
from pathlib import Path

import cadquery as cq
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepLib import BRepLib
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape

sys.path.insert(0, str(Path(__file__).resolve().parent))
import node_b as nb  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "drawings"
META = {p["pn"]: p for p in json.loads((ROOT / "out-b" / "parts.json").read_text())["parts"]}
TODAY = date.today().isoformat()
W, H = 420.0, 297.0                     # A3 landscape, mm
M = 10.0                                # border margin
INK, HID, DIM, ACC = "#16191c", "#7d858d", "#2f6fb0", "#e8590c"

# ------------------------------------------------------------------ hidden-line projection
VIEWS = {   # (direction towards the viewer, x axis of the view); third-angle placement
    "front": ((0, -1, 0), (1, 0, 0)),
    "top": ((0, 0, 1), (1, 0, 0)),
    "right": ((1, 0, 0), (0, 1, 0)),
    "iso": ((1, -1, 0.9), (1, 1, 0)),
}


def project(shape, view, smooth=False):
    n, x = VIEWS[view]
    hlr = HLRBRep_Algo()
    hlr.Add(shape.wrapped)
    hlr.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(), gp_Dir(*n), gp_Dir(*x))))
    hlr.Update()
    hlr.Hide()
    hs = HLRBRep_HLRToShape(hlr)
    vis = [hs.VCompound(), hs.OutLineVCompound()] + ([hs.Rg1LineVCompound()] if smooth else [])
    hid = [hs.HCompound(), hs.OutLineHCompound()]
    return polylines(vis), polylines(hid)


def polylines(comps):
    out = []
    for c in comps:
        if c.IsNull():
            continue
        BRepLib.BuildCurves3d_s(c, 1e-6, MaxSegment=200)
        for e in cq.Shape.cast(c).Edges():
            a = BRepAdaptor_Curve(e.wrapped)
            d = GCPnts_QuasiUniformDeflection(a, 0.02)
            if d.IsDone() and d.NbPoints() > 1:
                pts = [d.Value(i) for i in range(1, d.NbPoints() + 1)]
                out.append([(p.X(), p.Y()) for p in pts])
    return out


def extent(lines):
    xs = [x for l in lines for x, _ in l]
    ys = [y for l in lines for _, y in l]
    return min(xs), min(ys), max(xs), max(ys)


# ------------------------------------------------------------------ SVG building blocks (sheet mm, y down)
class Sheet:
    def __init__(self, title):
        self.el = []
        self.title = title

    def add(self, s):
        self.el.append(s)

    def path(self, pts, cls):
        d = "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in pts)
        self.add(f'<path class="{cls}" d="{d}"/>')

    def text(self, x, y, t, size=3.2, anchor="middle", cls="t", rot=0, weight=None):
        tr = f' transform="rotate({rot} {x:.2f} {y:.2f})"' if rot else ""
        fw = f' font-weight="{weight}"' if weight else ""
        self.add(f'<text class="{cls}" x="{x:.2f}" y="{y:.2f}" font-size="{size}" text-anchor="{anchor}"{fw}{tr}>{esc(t)}</text>')

    def line(self, x1, y1, x2, y2, cls="d"):
        self.add(f'<line class="{cls}" x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}"/>')

    def arrow(self, x, y, ang):
        a, l, w = math.radians(ang), 2.6, 0.8
        p1 = (x - l * math.cos(a) + w * math.sin(a), y - l * math.sin(a) - w * math.cos(a))
        p2 = (x - l * math.cos(a) - w * math.sin(a), y - l * math.sin(a) + w * math.cos(a))
        self.add(f'<path class="ah" d="M{x:.2f},{y:.2f} L{p1[0]:.2f},{p1[1]:.2f} L{p2[0]:.2f},{p2[1]:.2f} Z"/>')

    def svg(self):
        return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}mm" height="{H}mm" font-family="IBM Plex Sans, DejaVu Sans, Arial, sans-serif">
<title>{esc(self.title)}</title>
<style>
.v{{fill:none;stroke:{INK};stroke-width:.35;stroke-linecap:round;stroke-linejoin:round}}
.h{{fill:none;stroke:{HID};stroke-width:.18;stroke-dasharray:1.6 .9}}
.c{{fill:none;stroke:{ACC};stroke-width:.15;stroke-dasharray:4 .8 .8 .8}}
.d{{stroke:{DIM};stroke-width:.18}} .ah{{fill:{DIM}}} .t{{fill:{INK}}} .dt{{fill:{DIM}}} .m{{fill:#5f6770}}
.f{{fill:none;stroke:{INK};stroke-width:.5}} .g{{fill:none;stroke:{INK};stroke-width:.25}} .a{{fill:{ACC}}}
</style>
<rect x="0" y="0" width="{W}" height="{H}" fill="#fff"/>
{chr(10).join(self.el)}
</svg>"""


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def frame(sh, info, sheet_no, sheets):
    """Border, zone marks, title block and projection symbol."""
    sh.add(f'<rect class="f" x="{M}" y="{M}" width="{W - 2 * M}" height="{H - 2 * M}"/>')
    for i in range(1, 8):
        x = M + (W - 2 * M) * i / 8
        sh.line(x, M, x, M + 3, "g"); sh.line(x, H - M, x, H - M - 3, "g")
    for i, ch in enumerate("12345678"):
        x = M + (W - 2 * M) * (i + 0.5) / 8
        sh.text(x, M + 2.6, ch, 2.4, cls="m"); sh.text(x, H - M - 0.8, ch, 2.4, cls="m")
    for i, ch in enumerate("ABCD"):
        y = M + (H - 2 * M) * (i + 0.5) / 4
        sh.text(M + 1.8, y, ch, 2.4, cls="m"); sh.text(W - M - 1.8, y, ch, 2.4, cls="m")
    # title block: 180 x 46 in the bottom-right corner
    x0, y0, x1, y1 = W - M - 180, H - M - 46, W - M, H - M
    sh.add(f'<rect class="f" x="{x0}" y="{y0}" width="180" height="46"/>')
    rows = [y0 + 14, y0 + 24, y0 + 34]
    for y in rows:
        sh.line(x0, y, x1, y, "g")
    for x in (x0 + 60, x0 + 120):
        sh.line(x, rows[0], x, y1, "g")
    sh.line(x0 + 150, y0, x0 + 150, rows[0], "g")
    sh.text(x0 + 4, y0 + 6.2, "SALTBACK  ·  DRAIN NODE", 3.6, "start", weight=600)
    sh.text(x0 + 4, y0 + 11.4, info["name"], 3.2, "start")
    sh.text(x0 + 165, y0 + 5.6, "PART NO.", 2.2, cls="m")
    sh.text(x0 + 165, y0 + 11.2, info["pn"], 4.0, weight=600)
    cells = [("MATERIAL", info["material"]), ("SCALE", info["scale"]), ("UNITS", "mm"),
             ("FINISH / PROCESS", info["process"]), ("REV", "B"), ("SHEET", f"{sheet_no} of {sheets}"),
             ("GENERAL TOLERANCE", info.get("tol", "±0.3 mm, ±1°")), ("DATE", TODAY), ("SOURCE", "device/cad/node_b.py")]
    for i, (k, v) in enumerate(cells):
        cx, cy = x0 + 3 + 60 * (i % 3), rows[i // 3]
        sh.text(cx, cy + 3.4, k, 2.1, "start", cls="m")
        sh.text(cx, cy + 8.2, v, 3.0, "start")
    # third-angle projection symbol
    sx, sy = x0 - 26, y1 - 12
    sh.add(f'<path class="g" d="M{sx},{sy - 4} L{sx + 8},{sy - 2.5} L{sx + 8},{sy + 2.5} L{sx},{sy + 4} Z"/>')
    sh.add(f'<circle class="g" cx="{sx + 17}" cy="{sy}" r="4"/><circle class="g" cx="{sx + 17}" cy="{sy}" r="1.8"/>')
    sh.text(sx + 10, sy + 9, "THIRD ANGLE", 2.1, cls="m")


def place(sh, lines, hidden, ox, oy, s, ext):
    """Draw projected polylines with their (xmin, ymin) at sheet (ox, oy) bottom-left, scale s."""
    x0, y0 = ext[0], ext[1]
    tf = lambda p: (ox + (p[0] - x0) * s, oy - (p[1] - y0) * s)
    for l in hidden:
        sh.path([tf(p) for p in l], "h")
    for l in lines:
        sh.path([tf(p) for p in l], "v")
    return tf


def dim_h(sh, xa, xb, y, yref, label=None):
    """Horizontal dimension between sheet x positions, dimension line at y, extension lines from yref."""
    g = 1.2 if y > yref else -1.2
    sh.line(xa, yref + g, xa, y + g * 1.5); sh.line(xb, yref + g, xb, y + g * 1.5)
    sh.line(xa, y, xb, y); sh.arrow(xa, y, 180); sh.arrow(xb, y, 0)
    sh.text((xa + xb) / 2, y - 1.0, label, 3.0, cls="dt")


def dim_v(sh, ya, yb, x, xref, label=None):
    g = 1.2 if x > xref else -1.2
    sh.line(xref + g, ya, x + g * 1.5, ya); sh.line(xref + g, yb, x + g * 1.5, yb)
    sh.line(x, ya, x, yb); sh.arrow(x, ya, -90 if ya < yb else 90); sh.arrow(x, yb, 90 if ya < yb else -90)
    sh.text(x - 1.0, (ya + yb) / 2, label, 3.0, cls="dt", rot=-90)


def fmt(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


SCALES = [(2, "2:1"), (1.5, "3:2"), (1, "1:1"), (0.75, "3:4"), (0.5, "1:2"), (0.4, "1:2.5"), (0.25, "1:4")]


def part_sheet(solid, info, notes, callouts, sheet_no, sheets, views=("front", "top", "right")):
    sh = Sheet(f"{info['pn']} {info['name']}")
    proj = {v: project(solid, v) for v in (*views, "iso")}
    ext = {v: extent(proj[v][0] + proj[v][1]) for v in proj}
    size = {v: (ext[v][2] - ext[v][0], ext[v][3] - ext[v][1]) for v in ext}
    fw, fh = size["front"]
    tw, th = size["top"]
    rw, rh = size["right"]
    gap = 26
    area_w, area_h = 255, 205
    s, sname = next(((k, n) for k, n in SCALES if (fw + rw) * k + gap <= area_w and (fh + th) * k + gap <= area_h), SCALES[-1])
    info = dict(info, scale=sname)
    ox, oy = M + 24, M + 22 + th * s + gap + fh * s          # front view bottom-left
    tf_front = place(sh, *proj["front"], ox, oy, s, ext["front"])
    place(sh, *proj["top"], ox, oy - fh * s - gap, s, ext["top"])
    place(sh, *proj["right"], ox + fw * s + gap, oy, s, ext["right"])
    sh.text(ox, oy - fh * s - gap - th * s - 4, "TOP", 2.6, "start", cls="m")
    sh.text(ox, oy + 16, "FRONT", 2.6, "start", cls="m")
    sh.text(ox + fw * s + gap, oy + 16, "RIGHT", 2.6, "start", cls="m")
    # overall dimensions
    dim_h(sh, ox, ox + fw * s, oy + 9, oy, fmt(fw))
    dim_v(sh, oy, oy - fh * s, ox - 9, ox, fmt(fh))
    dim_v(sh, oy - fh * s - gap, oy - fh * s - gap - th * s, ox - 9, ox, fmt(th))
    dim_h(sh, ox + fw * s + gap, ox + fw * s + gap + rw * s, oy + 9, oy, fmt(rw))
    # iso view, top right, scaled to fit a 120 x 95 box
    iw, ih = size["iso"]
    si = min(120 / iw, 95 / ih, s * 1.0)
    ix, iy = W - M - 20 - iw * si, M + 22 + ih * si
    place(sh, *proj["iso"], ix, iy, si, ext["iso"])
    sh.text(ix, M + 16, f"ISOMETRIC  (not to scale)", 2.6, "start", cls="m")
    # callouts and notes
    for k, t in enumerate(callouts):
        sh.text(W - M - 180, M + 172 + k * 5.2, f"{chr(65 + k)}.  {t}", 3.0, "start")
    nx, ny = W - M - 180, M + 172 + len(callouts) * 5.2 + 7
    sh.text(nx, ny, "NOTES", 2.6, "start", cls="m", weight=600)
    for k, t in enumerate(notes):
        sh.text(nx, ny + 5.2 + k * 4.6, f"{k + 1}.  {t}", 2.9, "start")
    frame(sh, info, sheet_no, sheets)
    return sh


def printed_info(pn, process="FDM print, ASA"):
    m = META[pn]
    return {"pn": pn, "name": m["name"], "material": m["material"], "process": process}


def drill_sheet(sheet_no, sheets):
    """B-101 drilling template: the bottom wall seen from outside, with each hole located from the box centre line."""
    sh = Sheet("B-101 drilling template")
    base = nb.junction_box_base()["abs_grey"][0]
    vis, hid = project(base, "front")
    ext = extent(vis + hid)
    s = 2.0
    fw, fh = ext[2] - ext[0], ext[3] - ext[1]
    ox, oy = M + 40, M + 60 + fh * s
    tf = place(sh, vis, [], ox, oy, s, ext)
    cx = tf((0, 0))[0]
    zf = lambda z: oy - (z - ext[1]) * s
    holes = [("vent", "Ø12.2", "B-104 breather vent"), ("sp13", "Ø13.2", "B-105 SP13 socket"), ("air", "Ø12.5", "B-103 gland, air probe"),
             ("surface", "Ø12.5", "B-103 gland, surface probe"), ("level", "Ø12.5", "B-103 gland, level sensor")]
    yh = zf(nb.PEN_Z)
    for i, (k, d, what) in enumerate(holes):
        x = cx + nb.PEN[k] * s
        sh.line(x - 9, yh, x + 9, yh, "c"); sh.line(x, yh - 9, x, yh + 9, "c")
        sh.text(x, yh - 17 - (i % 2) * 6, d, 3.2, cls="dt")
        sh.line(x, yh - 16 - (i % 2) * 6, x, yh - 13.5, "d")
        dim_h(sh, cx, x, oy + 12 + i * 8, oy, fmt(abs(nb.PEN[k]))) if nb.PEN[k] else None
    sh.line(cx, oy - fh * s - 6, cx, oy + 50, "c")
    sh.text(cx, oy - fh * s - 8, "℄ BOX", 2.6, cls="m")
    dim_v(sh, oy, yh, ox - 10, ox, fmt(nb.PEN_Z))
    dim_h(sh, ox, ox + fw * s, oy - fh * s - 14, oy - fh * s, fmt(fw))
    dim_v(sh, oy, oy - fh * s, ox + fw * s + 12, ox + fw * s, fmt(fh))
    sh.text(ox, M + 16, "BOTTOM WALL, SEEN FROM OUTSIDE  ·  SCALE 2:1  ·  print at 100% and tape on as a drilling template", 3.0, "start", cls="m")
    notes = ["Hole centres are 20 mm above the outside of the floor; x from the box centre line.",
             "Drill a 3 mm pilot, then step up; finish with a step drill. Deburr both sides.",
             "Check against your box: listings vary by a few mm. Keep 6 mm clear of the ribs.",
             "Fit glands and vent with their O-rings outside; tighten the nuts by hand + 1/4 turn.",
             "Keep the level-sensor gland plugged until the optional sensor is fitted."]
    for i, (k, d, what) in enumerate(holes):
        sh.text(M + 266, M + 150 + i * 5.4, f"{d:7s} {what}  (x = {fmt(nb.PEN[k])})", 3.0, "start")
    sh.text(M + 266, M + 182, "NOTES", 2.6, "start", cls="m", weight=600)
    for i, t in enumerate(notes):
        sh.text(M + 266, M + 187.4 + i * 5.0, f"{i + 1}.  {t}", 2.8, "start")
    frame(sh, {"pn": "B-101", "name": "Junction box: bottom-wall drilling", "material": "ABS (bought box)", "process": "Drill + deburr", "scale": "2:1",
               "tol": "±0.5 mm on hole positions"}, sheet_no, sheets)
    return sh


def assembly_sheet(sheet_no, sheets, image=None):
    sh = Sheet("Rev B assembly and parts list")
    if image:
        sh.add(f'<image href="{image}" x="{M + 6}" y="{M + 8}" width="215" height="215" preserveAspectRatio="xMidYMid meet"/>')
    sh.text(M + 8, M + 16, "EXPLODED ASSEMBLY  (not to scale)", 2.6, "start", cls="m")
    parts = list(META.values())
    x0, y0 = M + 228, M + 8
    cols = [(0, "ITEM"), (12, "PART NO."), (30, "DESCRIPTION"), (128, "QTY"), (138, "SOURCE")]
    sh.add(f'<rect class="g" x="{x0}" y="{y0}" width="172" height="{7 + 6.1 * len(parts)}"/>')
    for dx, t in cols:
        sh.text(x0 + dx + 2, y0 + 4.8, t, 2.2, "start", cls="m", weight=600)
    sh.line(x0, y0 + 7, x0 + 172, y0 + 7, "g")
    for i, p in enumerate(parts):
        y = y0 + 7 + 6.1 * (i + 1) - 1.8
        name = p["name"] if len(p["name"]) <= 52 else p["name"][:50] + "…"
        src = "print" if p["printed"] else ("optional" if p["optional"] else p["kind"].lower())
        for (dx, _), t in zip(cols, (str(i + 1), p["pn"], name, str(p["qty"]), src)):
            sh.text(x0 + dx + 2, y, t, 2.5, "start", cls="a" if (dx == 12 and p["printed"]) else "t")
    frame(sh, {"pn": "B-000", "name": "Drain node, Rev B: assembly", "material": "see parts list", "process": "Assemble per build guide", "scale": "NTS"},
          sheet_no, sheets)
    return sh


PRINT = ["ASA, 0.2 mm layers, 4 walls, 30 % gyroid infill.", "Print in the orientation of the STL (flat face down), no supports.",
         "Heat-set inserts: press at 230 °C, flush to 0.2 mm below the surface.", "Edges broken 0.5 mm unless shown."]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [
        ("B-107", nb.mounting_plate()["asa_graphite"][0], ["4× Ø3.4 thru, pitch 80 × 56: screws into the box floor bosses.",
                                                            "4× posts Ø6.4 with M3 × 4 heat-set inserts, perfboard pitch 82 × 62.",
                                                            "4× Ø9.6 clearance for the M4 box-to-wall-plate screws.",
                                                            "2× ribs locate the 18650 holder; 2× cable-tie slots each side."], PRINT),
        ("B-403", nb.sensor_head()["asa_orange"][0], ["Bore Ø27.8 thru: the sensor's 3/4\" thread passes, its hex shoulder sits on top.",
                                                       "Spigot Ø52.1 with 4 crush ribs: press fit into the 2\" PVC tube (ID 52.5).",
                                                       "Tether lug Ø4.8 hole; 3× Ø4 drain holes; Ø6.4 cable hole.",
                                                       "Collar Ø38 takes the B-411 hose clamp."], PRINT[:2] + ["Check the bore against your sensor before printing."]),
        ("B-404", nb.silt_cap_2in()["asa_orange"][0], ["Socket Ø60.8 × 25 deep: slides over the 2\" PVC tube (OD 60.3).",
                                                        "8× slots 18 × 3.4 let silt wash out; Ø10 centre drain.",
                                                        "12 grip ribs for removal with gloves."], PRINT[:2]),
        ("B-501", nb.wall_plate()["asa_orange"][0], ["4× Ø6.8 countersunk 90° for 6 × 45 concrete screws, pitch 134 × 96.",
                                                      "4× Ø5.6 for M4 heat-set inserts, pitch 96 × 40 (matches the box base).",
                                                      "Window 60 × 40 saves material and lets water drain."], PRINT),
    ]
    sheets = len(jobs) + 2
    pages = []
    img = OUT / "assembly.png"
    pages.append(("b-000", assembly_sheet(1, sheets, "assembly.png" if img.exists() else None)))
    pages.append(("b-101", drill_sheet(2, sheets)))
    for i, (pn, solid, callouts, notes) in enumerate(jobs):
        info = printed_info(pn)
        m = META[pn]
        notes = notes + [f"Volume {m['volume_cm3']} cm³, about {m['mass_g']} g of {m['material']}."]
        pages.append((pn.lower(), part_sheet(solid, info, notes, callouts, i + 3, sheets)))
        print("drew", pn, flush=True)
    for slug, sh in pages:
        (OUT / f"{slug}.svg").write_text(sh.svg())
    write_index(pages)
    make_pdf()


def write_index(pages):
    sheets = "\n".join(f'<section class="sheet" id="{slug}"><img src="{slug}.svg" alt="{esc(sh.title)}"></section>' for slug, sh in pages)
    nav = " · ".join(f'<a href="#{slug}">{esc(slug.upper())}</a>' for slug, _ in pages)
    (OUT / "index.html").write_text(f"""<!doctype html>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Saltback Rev B Drawings</title>
<style>
:root {{ --bg: #e9ecef; --ink: #14171a; --muted: #5f6770; --accent: #e8590c; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg: #111315; --ink: #eceef0; --muted: #9aa3ad; --accent: #ff7a33; }} }}
body {{ margin: 0; background: var(--bg); color: var(--ink); font: 14px/1.5 "IBM Plex Sans", system-ui, sans-serif; }}
header {{ max-width: 1200px; margin: 0 auto; padding: 24px 16px 8px; }}
h1 {{ font-size: 20px; margin: 0; }} p {{ color: var(--muted); margin: 4px 0 0; }} a {{ color: var(--accent); }}
nav {{ margin-top: 8px; font: 12.5px "IBM Plex Mono", ui-monospace, monospace; }}
.sheet {{ max-width: 1200px; margin: 16px auto; padding: 0 16px; scroll-margin-top: 12px; }}
.sheet img {{ display: block; width: 100%; height: auto; background: #fff; box-shadow: 0 6px 24px rgba(0,0,0,.12); }}
@page {{ size: 420mm 297mm; margin: 0; }}
@media print {{ header {{ display: none; }} body {{ background: #fff; }} .sheet {{ margin: 0; padding: 0; max-width: none; page-break-after: always; }}
  .sheet img {{ width: 420mm; height: 297mm; box-shadow: none; }} }}
</style>
<header><h1>Saltback drain node · Rev B drawings</h1>
<p>Hidden-line views of the same solids as the STEP files, third-angle, in millimetres. <a href="saltback-drawings-rev-b.pdf">Download all sheets as one PDF (A3)</a> · <a href="../viewer/">3D model</a></p>
<nav>{nav}</nav></header>
{sheets}
""")


def make_pdf():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Python playwright not installed: skipped the PDF (print index.html to A3 landscape instead)")
        return
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.goto((OUT / "index.html").as_uri())
        pg.wait_for_timeout(800)
        pg.pdf(path=str(OUT / "saltback-drawings-rev-b.pdf"), width="420mm", height="297mm", print_background=True)
        b.close()
    print("wrote", OUT / "saltback-drawings-rev-b.pdf")


if __name__ == "__main__":
    main()
