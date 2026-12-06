"""Saltback drain node, Rev B: the low-cost build from the AliExpress parts list, modelled in detail.

    python device/cad/node_b.py          (run from the saltback folder; needs `pip install cadquery trimesh`)
    python device/cad/check_exports.py device/out-b
    python device/cad/drawings_b.py      (dimensioned 2D drawings, PDF + SVG)

One node at real size, in millimetres. Every part is built from bodies with a finish (blue circuit board, black chip,
gold pin, steel screw, ...), so the STEP and GLB files carry real colours part by part. Printed parts stay single
solids so they can be sliced. Writes device/out-b/ (STEP + STL per part, assembly STEP + GLB, parts.json), the viewer
data in device/viewer/b/ and web/device/parts-data.js.

Bought parts follow typical listings and datasheets (board outlines, pin pitch, connector sizes); small surface parts
are placed to look right, not copied from a specific board. Measure what arrives before printing.
"""
import base64
import json
import math
import sys
from pathlib import Path

import cadquery as cq
from cadquery import Vector as V

sys.path.insert(0, str(Path(__file__).resolve().parent))
from saltback_node import wp, rbox, cyl, corners, fix_glb, DENS  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out-b"
GH = "https://github.com/pingusbot67-wq/diamond-challenge-stuff/blob/claude/clever-fermi-0by41q/saltback/device/out-b"

# Edge breaks are cosmetic: if OCCT can't chamfer or fillet a detailed body, keep it sharp instead of failing the build.
def _safe(name):
    orig = getattr(cq.Workplane, name)

    def f(self, *a, **k):
        try:
            out = orig(self, *a, **k)
            if out.val().isValid():
                return out
        except Exception:
            pass
        return self.newObject([self.findSolid()])
    setattr(cq.Workplane, name, f)


_safe("chamfer")
_safe("fillet")

# ------------------------------------------------------------------ finishes (colour per body; the viewer maps them to materials)
FIN = {
    "abs_grey": (0.80, 0.82, 0.84), "abs_white": (0.93, 0.94, 0.95), "asa_graphite": (0.24, 0.26, 0.29), "asa_orange": (0.91, 0.35, 0.05),
    "pcb_blue": (0.09, 0.22, 0.52), "pcb_black": (0.07, 0.08, 0.09), "pcb_green": (0.08, 0.36, 0.22), "fr4": (0.78, 0.62, 0.36),
    "ic": (0.06, 0.06, 0.07), "metal": (0.80, 0.81, 0.82), "steel": (0.70, 0.72, 0.74), "gold": (0.86, 0.68, 0.26), "brass": (0.78, 0.62, 0.28),
    "plastic_black": (0.10, 0.10, 0.11), "plastic_white": (0.93, 0.93, 0.90), "plastic_blue": (0.14, 0.36, 0.78), "terminal_green": (0.12, 0.52, 0.28),
    "rubber": (0.13, 0.13, 0.14), "ceramic": (0.84, 0.80, 0.70), "resistor": (0.83, 0.74, 0.58), "led_red": (0.88, 0.12, 0.10),
    "led_blue": (0.20, 0.42, 0.95), "cell_blue": (0.16, 0.34, 0.62), "pvc": (0.87, 0.88, 0.87), "graphite": (0.20, 0.20, 0.22),
    "wire_red": (0.80, 0.12, 0.10), "wire_black": (0.08, 0.08, 0.09), "wire_yellow": (0.92, 0.74, 0.10), "wire_green": (0.10, 0.55, 0.30),
    "wire_blue": (0.15, 0.36, 0.82), "wire_white": (0.92, 0.92, 0.92), "foil": (0.83, 0.84, 0.86), "silica": (0.96, 0.96, 0.94),
}


class Body(dict):
    """finish -> list of cq shapes."""

    def add(self, fin, w):
        if w is None:
            return self
        shapes = w.vals() if isinstance(w, cq.Workplane) else (list(w) if isinstance(w, (list, tuple)) else [w])
        self.setdefault(fin, []).extend(s for s in shapes if isinstance(s, cq.Shape))
        return self

    def merge(self, other, loc=None):
        for fin, shapes in other.items():
            self.setdefault(fin, []).extend(s.moved(loc) if loc else s for s in shapes)
        return self

    def moved(self, loc):
        return Body().merge(self, loc)


def L(x=0, y=0, z=0, rz=0, rx=0, ry=0):
    loc = cq.Location(V(x, y, z))
    if rz:
        loc = loc * cq.Location(V(0, 0, 0), V(0, 0, 1), rz)
    if rx:
        loc = loc * cq.Location(V(0, 0, 0), V(1, 0, 0), rx)
    if ry:
        loc = loc * cq.Location(V(0, 0, 0), V(0, 1, 0), ry)
    return loc


def soft(w, sel, r, kind="chamfer"):
    """Chamfer or fillet the selected edges; keep the body unchanged if OCCT can't do it."""
    try:
        e = w.faces(sel).edges() if sel.startswith(("<", ">")) else w.edges(sel)
        out = e.chamfer(r) if kind == "chamfer" else e.fillet(r)
        return out if out.val().isValid() else w
    except Exception:
        return w


def box(w, d, h, x=0, y=0, z=0, r=0):
    b = wp().box(w, d, h, centered=(True, True, False))
    if r:
        b = b.edges("|Z").fillet(min(r, w / 2 - 0.01, d / 2 - 0.01))
    return b.translate((x, y, z))


def cylx(r, h, x=0, y=0, z=0):
    return wp("YZ").circle(r).extrude(h).translate((x, y, z))


def cyly(r, h, x=0, y=0, z=0):
    return wp("XZ").circle(r).extrude(-h).translate((x, y, z))


def hexp(af, h, x=0, y=0, z=0, round_to=None):
    """Hex prism by across-flats size, corners rounded off like a moulded or machined nut."""
    hx = wp().polygon(6, af / math.cos(math.pi / 6)).extrude(h)
    hx = hx.intersect(cyl(round_to or af / 2 * 1.08, h))
    return hx.translate((x, y, z))


def grooves(w, r_out, depth, z0, z1, pitch, width):
    """Cut thread-like ring grooves into a cylinder (axis z) between z0 and z1."""
    z = z0
    while z + width <= z1:
        w = w.cut(cyl(r_out + 1, width, z=z).cut(cyl(r_out - depth, width + 0.2, z=z - 0.1)))
        z += pitch
    return w


def flutes(w, r, n, width, depth, z0, h):
    for k in range(n):
        a = 360 * k / n
        w = w.cut(box(width, depth * 2, h, r, 0, z0).rotate((0, 0, 0), (0, 0, 1), a))
    return w


def sweep_wire(points, r):
    pts = [V(*p) for p in points]
    path = cq.Wire.assembleEdges([cq.Edge.makeSpline(pts)])
    prof = cq.Wire.makeCircle(r, pts[0], (pts[1] - pts[0]).normalized())
    return cq.Solid.sweep(prof, [], path, True, True)


# ------------------------------------------------------------------ small electronic parts (local frame: z = 0 on the board top)
def chip(l, w, h, x, y, z=0, rot=0, body="ic"):
    """Two-terminal SMD part (resistor, capacitor, LED): body + tinned ends."""
    b = Body()
    end = min(0.35, l * 0.22)
    b.add(body, box(l - 2 * end, w, h, 0, 0, 0))
    b.add("metal", box(end, w, h, -(l - end) / 2, 0, 0)).add("metal", box(end, w, h, (l - end) / 2, 0, 0))
    return b.moved(L(x, y, z, rot))


def gullwing(n_side, pitch, body_l, body_w, h, x, y, z=0, rot=0, lead_out=1.0):
    """SOIC / TSSOP / SOT style package: body on two sides of gull-wing leads."""
    b = Body().add("ic", box(body_l, body_w, h, 0, 0, 0.1, 0.15))
    span = (n_side - 1) * pitch
    for i in range(n_side):
        px = -span / 2 + i * pitch
        for s in (-1, 1):
            b.add("metal", box(0.4 if pitch > 0.8 else 0.25, lead_out, 0.15, px, s * (body_w / 2 + lead_out / 2), 0))
            b.add("metal", box(0.4 if pitch > 0.8 else 0.25, 0.25, h * 0.55, px, s * (body_w / 2 + 0.1), 0.1))
    b.add("metal", cyl(0.25, 0.05, -body_l / 2 + 0.8, -body_w / 2 + 0.8, h + 0.1))   # pin-1 dot (shiny)
    return b.moved(L(x, y, z, rot))


def sot23(x, y, z=0, rot=0, six=False):
    b = Body().add("ic", box(2.9, 1.6, 1.0, 0, 0, 0.1, 0.1))
    pins = [(-0.95, -1), (0.95, -1), (0, 1)] if not six else [(-0.95, -1), (0, -1), (0.95, -1), (-0.95, 1), (0, 1), (0.95, 1)]
    for px, s in pins:
        b.add("metal", box(0.4, 0.6, 0.15, px, s * 1.05, 0))
    return b.moved(L(x, y, z, rot))


def qfn(size, h, x, y, z=0):
    b = Body().add("ic", box(size, size, h, 0, 0, 0, 0.1))
    n = int(size / 0.5) - 2
    for i in range(n):
        p = -((n - 1) * 0.5) / 2 + i * 0.5
        for s in (-1, 1):
            b.add("metal", box(0.25, 0.1, 0.2, p, s * (size / 2 + 0.03), 0)).add("metal", box(0.1, 0.25, 0.2, s * (size / 2 + 0.03), p, 0))
    return b.moved(L(x, y, z))


def usb_c(x, y, z=0, rot=0):
    """USB-C receptacle, opening facing -x in its own frame (rot turns it)."""
    shell = wp("YZ").slot2D(8.94, 3.16, 0).extrude(7.35).translate((-3.675, 0, 1.58))
    shell = shell.cut(wp("YZ").slot2D(8.34, 2.56, 0).extrude(6.4).translate((-4.0, 0, 1.58)))
    tongue = box(5.0, 6.6, 0.7, -1.2, 0, 1.23)
    b = Body().add("metal", shell).add("plastic_black", tongue)
    for py in (-3.6, -1.2, 1.2, 3.6):
        b.add("metal", box(0.8, 0.5, 0.3, 3.6, py, 0))
    return b.moved(L(x, y, z, rot))


def tact_button(x, y, z=0, rot=0):
    return Body().add("metal", box(3.0, 2.0, 0.9, 0, 0, 0, 0.2)).add("plastic_white", box(1.6, 1.0, 0.6, 0, 0, 0.9, 0.3)).moved(L(x, y, z, rot))


def male_header(n, x0, y0, axis="x", board_t=1.2, pitch=2.54):
    """Header soldered under a module: black spacer below the board, gold pins through it."""
    b = Body()
    span = (n - 1) * pitch
    for i in range(n):
        p = -span / 2 + i * pitch
        px, py = (x0 + p, y0) if axis == "x" else (x0, y0 + p)
        b.add("plastic_black", box(2.5, 2.5, 2.5, px, py, -2.5, 0.2))
        b.add("gold", box(0.64, 0.64, 2.5 + 6.0 + board_t + 1.4, px, py, -8.5))
    return b


def female_header(n, x0, y0, axis="x", pitch=2.54):
    """Header socket on the perfboard (z = 0 at the board top), 8.5 mm tall."""
    span = (n - 1) * pitch
    w, d = (n * pitch, 2.54) if axis == "x" else (2.54, n * pitch)
    h = box(w, d, 8.5, x0, y0, 0, 0.15)
    for i in range(n):
        p = -span / 2 + i * pitch
        px, py = (x0 + p, y0) if axis == "x" else (x0, y0 + p)
        h = h.cut(box(0.9, 0.9, 3, px, py, 6.0))
    return Body().add("plastic_black", h)


def axial_resistor(x, y, z=0, rot=0, bands=("wire_yellow", "plastic_blue", "wire_red")):
    """1/4 W resistor lying on the board, leads bent down into holes 10.16 mm apart."""
    b = Body()
    body = cylx(1.15, 6.0, -3.0, 0, 1.6).faces("<X or >X").edges().fillet(0.5)
    b.add("resistor", body)
    for i, fin in enumerate(bands):
        b.add(fin, cylx(1.2, 0.55, -2.0 + i * 0.9, 0, 1.6))
    b.add("gold", cylx(1.2, 0.55, 1.9, 0, 1.6))
    for s in (-1, 1):
        b.add("metal", cylx(0.25, 1.9, -5.08 if s < 0 else 3.0, 0, 1.6))
        b.add("metal", cyl(0.25, 1.6 + 1.6, s * 5.08, 0, -1.6))
    return b.moved(L(x, y, z, rot))


def screw_terminal(n, pitch=5.08, h=10.0, fin="terminal_green"):
    """PCB screw terminal, wire entries facing -y, z = 0 on the board."""
    w = n * pitch
    housing = box(w, 7.6, h, 0, 0, 0, 0.3)
    housing = housing.cut(box(w + 2, 3.0, 3.0, 0, -3.8 - 0.1, h - 3.0).rotate((0, -3.8, h), (1, -3.8, h), 35))   # sloped front top
    b = Body()
    for i in range(n):
        px = -w / 2 + pitch / 2 + i * pitch
        housing = housing.cut(box(3.4, 6.0, 3.6, px, -1.4, 1.6))               # wire entry
        housing = housing.cut(cyl(1.6, 4, px, 1.0, h - 3.5))                     # screw well
        b.add("metal", cyl(1.45, 1.0, px, 1.0, h - 2.6).cut(box(0.5, 3.4, 0.6, px, 1.0, h - 2.0)))   # slotted screw head
        b.add("metal", box(3.0, 0.6, 3.0, px, -1.4, 1.9).cut(box(2.2, 1, 2.2, px, -1.4, 2.3)))        # clamp
        b.add("metal", box(0.8, 0.8, 3.5, px, 1.5, -3.5))                                             # pin
    return b.add(fin, housing)


# ------------------------------------------------------------------ the modules (board bottom at z = 0, male headers below)
def pcb(w, d, t, fin, holes=(), r=0.8, mount=()):
    b = box(w, d, t, 0, 0, 0, r)
    for (hx, hy) in holes:
        b = b.cut(cyl(0.5, t + 2, hx, hy, -1))
    for (hx, hy, hr) in mount:
        b = b.cut(cyl(hr, t + 2, hx, hy, -1))
    return Body().add(fin, b)


def pin_row(n, x0, y0, axis="x", pitch=2.54):
    span = (n - 1) * pitch
    return [((x0 - span / 2 + i * pitch, y0) if axis == "x" else (x0, y0 - span / 2 + i * pitch)) for i in range(n)]


ESP_PINS = [(8, 0.0, 7.62, "x"), (8, 0.0, -7.62, "x")]


def esp32c3_supermini():
    t = 1.0
    holes = [p for n, x, y, a in ESP_PINS for p in pin_row(n, x, y, a)]
    b = pcb(22.52, 18.0, t, "pcb_black", holes, 0.6)
    b.merge(qfn(5.0, 0.85, 1.5, 0.3, t))
    b.merge(chip(2.0, 1.6, 0.5, -3.6, 3.0, t, 0, "metal"))                        # crystal
    b.add("ceramic", box(2.0, 6.2, 1.0, 9.3, 0.0, t, 0.2))                        # chip antenna
    b.merge(usb_c(-8.6, 0.0, t, 0))
    b.merge(tact_button(-3.2, -4.6, t)).merge(tact_button(3.0, -4.6, t))
    b.merge(sot23(-3.2, 4.4, t, 0, six=False))                                    # LDO
    b.merge(chip(1.6, 0.8, 0.45, 5.8, 4.6, t, 0, "led_red")).merge(chip(1.6, 0.8, 0.45, 5.8, -4.0, t, 0, "led_blue"))
    for x, y in ((-0.8, 4.4), (1.0, 4.4), (4.6, 2.6), (4.6, -1.6), (-1.6, -3.2), (6.8, 0.6)):
        b.merge(chip(1.0, 0.5, 0.35, x, y, t, 90, "ceramic"))
    for n, x, y, a in ESP_PINS:
        b.merge(male_header(n, x, y, a, t))
    return b


RS485_PINS = [(4, -20.3, 0.0, "y")]


def rs485_module():
    t = 1.6
    holes = [p for n, x, y, a in RS485_PINS for p in pin_row(n, x, y, a)]
    b = pcb(44.0, 14.0, t, "pcb_blue", holes, 0.8, mount=[(-15.5, 4.5, 1.5), (-15.5, -4.5, 1.5)])
    b.merge(gullwing(4, 1.27, 4.9, 3.9, 1.5, -5.0, 0.0, t))                         # MAX3485
    b.merge(sot23(3.5, 3.2, t)).merge(sot23(3.5, -3.2, t))                          # TVS / transistors
    for x, y in ((-10.5, 3.6), (-10.5, -3.6), (-1.0, 4.6), (-1.0, -4.6), (7.5, 0.0)):
        b.merge(chip(2.0, 1.25, 0.5, x, y, t, 90, "ic"))
    b.merge(chip(1.6, 0.8, 0.5, -12.5, 0.0, t, 90, "led_red"))
    b.merge(screw_terminal(2, 5.08, 10.0, "plastic_blue").moved(L(16.0, 0.0, t, 90)))
    for n, x, y, a in RS485_PINS:
        b.merge(male_header(n, x, y, a, t))
    return b


RTC_PINS = [(6, -17.4, 0.0, "y"), (4, 17.4, 0.0, "y")]


def ds3231_zs042():
    t = 1.6
    holes = [p for n, x, y, a in RTC_PINS for p in pin_row(n, x, y, a)]
    b = pcb(38.0, 22.0, t, "pcb_blue", holes, 0.8, mount=[(-11.5, 8.5, 1.2), (11.5, 8.5, 1.2)])
    b.merge(gullwing(8, 1.27, 10.3, 7.5, 2.35, -4.5, -1.0, t))                       # DS3231SN, SOIC-16W
    b.merge(gullwing(4, 1.27, 4.9, 3.9, 1.5, 8.0, -4.0, t))                          # AT24C32
    b.merge(gullwing(4, 1.27, 4.0, 2.0, 0.6, 8.0, 4.4, t, 0, 0.4))                   # resistor network
    b.merge(chip(1.6, 0.8, 0.5, -12.0, -7.5, t, 0, "led_red"))
    for x, y in ((-12.0, 6.5), (-9.0, 6.5), (2.0, 6.5), (4.5, 6.5), (13.0, -7.0)):
        b.merge(chip(1.6, 0.8, 0.5, x, y, t, 0, "ic"))
    holder = cyl(11.0, 3.2, 4.0, 0.0, -3.2).cut(cyl(10.2, 3.0, 4.0, 0.0, -3.0)).cut(box(8, 24, 4, 14.5, 0, -3.5))
    b.add("plastic_black", holder).add("metal", cyl(10.0, 3.0, 4.0, 0.0, -3.0))       # CR2032 under the board
    for n, x, y, a in RTC_PINS:
        b.merge(male_header(n, x, y, a, t))
    return b


MT_PINS = [(1, -15.6, 5.6, "x"), (1, -15.6, -5.6, "x"), (1, 15.6, 5.6, "x"), (1, 15.6, -5.6, "x")]


def mt3608_module():
    t = 1.2
    holes = [p for n, x, y, a in MT_PINS for p in pin_row(n, x, y, a)]
    b = pcb(36.0, 17.0, t, "pcb_blue", holes, 0.8)
    b.merge(sot23(-2.5, -3.0, t, 90, six=True))                                      # MT3608
    ind = box(5.8, 5.2, 4.5, -8.5, 2.6, t, 1.0)
    b.add("ic", ind).add("metal", box(4.0, 4.0, 0.05, -8.5, 2.6, t + 4.5))            # CD54 inductor
    b.merge(chip(4.3, 2.6, 2.1, 3.0, 4.6, t, 0, "ic"))                               # SS34 diode
    b.add("plastic_white", box(0.6, 2.62, 2.12, 4.4, 4.6, t))                        # cathode band
    for x, y in ((-12.5, -1.0), (12.0, -5.2)):
        b.merge(chip(3.2, 1.6, 1.5, x, y, t, 90, "ceramic"))
    b.merge(chip(1.6, 0.8, 0.5, 1.0, -4.8, t, 0, "ic")).merge(chip(1.6, 0.8, 0.5, -2.0, 5.8, t, 0, "ic"))
    pot = box(9.5, 4.8, 9.0, 9.0, 0.6, t, 0.4)
    b.add("plastic_blue", pot).add("brass", cyl(1.1, 0.8, 12.5, 0.6, t + 9.0).cut(box(0.4, 3, 0.6, 12.5, 0.6, t + 9.3)))
    for n, x, y, a in MT_PINS:
        b.merge(male_header(n, x, y, a, t))
    return b


TP_PINS = [(1, 12.6, y, "x") for y in (-6.4, -2.2, 2.2, 6.4)]


def tp4056_module():
    t = 1.2
    holes = [p for n, x, y, a in TP_PINS for p in pin_row(n, x, y, a)]
    b = pcb(28.0, 17.0, t, "pcb_blue", holes, 0.8)
    b.merge(usb_c(-10.4, 0.0, t, 0))
    b.merge(gullwing(4, 1.27, 4.9, 3.9, 1.5, 0.5, 0.0, t))                            # TP4056
    b.merge(sot23(7.0, 4.2, t, 0, six=True)).merge(gullwing(4, 0.65, 3.0, 4.4, 1.0, 7.0, -3.4, t, 0, 0.6))   # DW01A, FS8205A
    b.merge(chip(2.0, 1.25, 0.6, -4.6, 6.0, t, 0, "led_red")).merge(chip(2.0, 1.25, 0.6, -4.6, -6.0, t, 0, "led_blue"))
    for x, y in ((-1.5, 6.0), (2.5, 6.0), (-1.5, -6.0), (2.5, -6.0), (9.5, 0.0)):
        b.merge(chip(1.6, 0.8, 0.5, x, y, t, 0, "ic"))
    for n, x, y, a in TP_PINS:
        b.merge(male_header(n, x, y, a, t))
    return b


def power_switches():
    """Two AO3401 and one 2N7002 on SOT-23 adapter boards, and the five resistors, z = 0 on the perfboard."""
    b = Body()
    for x in (-8.0, 0.0, 8.0):
        b.add("plastic_black", box(7.6, 2.5, 2.5, x, 4.0, 0, 0.2))
        for px in (-2.54, 0.0, 2.54):
            b.add("gold", box(0.64, 0.64, 2.5 + 3.0 + 0.8 + 1.0, x + px, 4.0, -3.0))
        b.add("pcb_green", box(7.6, 8.0, 0.8, x, 4.0 + 2.0, 2.5, 0.5))
        b.merge(sot23(x, 7.2, 3.3))
    for i, (x, bands) in enumerate(((-12.0, ("wire_red", "wire_black", "wire_yellow")), (-6.0, ("wire_red", "wire_black", "wire_yellow")),
                                    (0.0, ("wire_red", "wire_black", "wire_yellow")), (6.0, ("wire_yellow", "wire_blue", "wire_red")),
                                    (12.0, ("wire_red", "wire_red", "wire_yellow")))):
        b.merge(axial_resistor(x, -5.0, 0, 90, bands))
    return b


# ------------------------------------------------------------------ junction box (box frame: base floor z = 0, lid on top)
BX, BY, BZ_BASE, BZ_LID, BT, BR = 115.0, 90.0, 40.0, 15.0, 2.5, 6.0
BOSS_IN = (BX / 2 - 7, BY / 2 - 7)               # lid screw bosses
MOUNT_IN = (48.0, 20.0)                           # box-to-wall-plate screws through the base
PLATE_Z = BT
DECK_Z = 28.0                                     # perfboard underside
DK = DECK_Z + 1.6                                 # perfboard top
MOD_Z = DK + 8.5 + 2.5                            # module board bottom: female header + male spacer
PEN_Z = 20.0
PEN = {"vent": -46.0, "sp13": -25.0, "air": 0.0, "surface": 22.0, "level": 44.0}
WALLPLATE_T = 6.0
TO_WORLD = cq.Location(V(0, -WALLPLATE_T, BY / 2)) * cq.Location(V(0, 0, 0), V(1, 0, 0), 90)
WALL_Y = -BZ_BASE / 2 - WALLPLATE_T              # world y of the bottom wall's centre line (where fittings go)


def in_box(x=0, y=0, z=0, rz=0):
    return TO_WORLD * L(x, y, z, rz)


def world(x=0, y=0, z=0, rz=0):
    return L(x, y, z, rz)


def junction_box_base():
    b = rbox(BX, BY, BZ_BASE, BR).faces("<Z").edges().fillet(2).faces(">Z").shell(-BT)
    o, i = rbox(BX - BT + 1.0, BY - BT + 1.0, 1.6, BR - BT / 2 + 0.5, BZ_BASE), rbox(BX - BT - 1.0, BY - BT - 1.0, 1.8, BR - BT / 2 - 0.5, BZ_BASE - 0.1)
    b = b.union(o.cut(i))                                                             # sealing tongue on the rim
    for x, y in corners(*BOSS_IN):
        b = b.union(cyl(5.0, BZ_BASE - BT, x, y, BT)).cut(cyl(1.6, 14, x, y, BZ_BASE - 13))
    for x, y in corners(*MOUNT_IN):                                                   # base mounting holes with raised pads
        b = b.union(cyl(4.5, 1.2, x, y, BT)).cut(cyl(2.25, BT + 3, x, y, -1))
    for x, y in corners(40, 28):                                                      # internal plate bosses
        b = b.union(cyl(3.5, 4, x, y, BT)).cut(cyl(1.25, 5, x, y, BT))
    for x in (-30.0, 0.0, 30.0):                                                       # stiffening ribs on the long walls
        for s in (-1, 1):
            b = b.union(box(1.6, 3.0, BZ_BASE - BT - 6, x, s * (BY / 2 - BT - 1.5), BT))
    b = b.cut(rbox(BX - 16, BY - 16, 0.5, 3, -0.01))                                  # moulded panel under the base
    for k, x in PEN.items():
        d = {"vent": 12.2, "sp13": 13.2}.get(k, 12.5)
        b = b.cut(wp("XZ").center(x, PEN_Z).circle(d / 2).extrude(-BT - 4).translate((0, -BY / 2 - 1, 0)))
    return Body().add("abs_grey", b)


def junction_box_lid():
    l = rbox(BX, BY, BZ_LID, BR).faces(">Z").edges().fillet(3).faces("<Z").shell(-BT)
    for x, y in corners(*BOSS_IN):
        l = l.union(cyl(5.0, BZ_LID - BT, x, y, 0))
        l = l.cut(cyl(1.8, BZ_LID + 2, x, y, -1)).cut(cyl(3.9, 3.0, x, y, BZ_LID - 3.0))   # screw hole + pocket
    l = l.cut(rbox(BX - BT + 1.4, BY - BT + 1.4, 2.0, BR - BT / 2 + 0.7, -0.01).cut(rbox(BX - BT - 1.4, BY - BT - 1.4, 2.2, BR - BT / 2 - 0.7, -0.1)))
    l = l.cut(rbox(BX - 34, BY - 26, 0.6, 3, BZ_LID - 0.6))                           # label panel
    try:
        txt = wp().workplane(offset=BZ_LID - 0.6).text("SALTBACK", 10, 0.6, font="DejaVu Sans", kind="bold", halign="center", valign="center")
        sub = wp().workplane(offset=BZ_LID - 0.6).center(0, -11).text("DRAIN NODE  ·  REV B  ·  IP67", 3.6, 0.6, font="DejaVu Sans", halign="center", valign="center")
        l = l.union(txt.translate((0, 3, 0))).union(sub)
    except Exception:
        pass
    b = Body().add("abs_white", l)
    b.add("rubber", rbox(BX - BT + 1.2, BY - BT + 1.2, 1.4, BR - BT / 2 + 0.6, 0.4).cut(rbox(BX - BT - 1.2, BY - BT - 1.2, 1.6, BR - BT / 2 - 0.6, 0.3)))
    for x, y in corners(*BOSS_IN):                                                    # captive lid screws
        head = cyl(3.6, 2.4, x, y, BZ_LID - 3.0).faces(">Z").edges().fillet(1.0)
        head = head.cut(box(0.8, 4.0, 1.2, x, y, BZ_LID - 1.8)).cut(box(4.0, 0.8, 1.2, x, y, BZ_LID - 1.8))
        b.add("steel", head).add("steel", cyl(1.6, 12.4, x, y, BZ_LID - 15.4))
    return b


def mounting_plate():
    p = rbox(104, 78, 2.5, 4).faces(">Z").edges().chamfer(0.6)
    for x, y in corners(40, 28):
        p = p.cut(wp().pushPoints([(x, y)]).cskHole(3.4, 6.4, 90).translate((0, 0, 2.5)) if False else cyl(1.7, 5, x, y, -1))
    for x, y in corners(*MOUNT_IN):
        p = p.cut(cyl(4.8, 5, x, y, -1))                                               # clearance for the box screws
    for x, y in corners(41, 31):
        post = cyl(3.2, DECK_Z - PLATE_Z - 2.5, x, y, 2.5).faces(">Z").edges().chamfer(0.5)
        p = p.union(post).union(cyl(4.6, 1.5, x, y, 2.5)).cut(cyl(2.0, 8, x, y, DECK_Z - PLATE_Z - 7.5))
    for y in (-11.0, 31.0):
        p = p.union(box(70, 2.0, 4.0, 0, y, 2.5, 0.5))
    for x in (-25, 25):
        p = p.cut(wp().pushPoints([(x, -14.5), (x, 34.5)]).rect(3.2, 5).extrude(5).translate((0, 0, -1)))
    p = p.cut(wp().pushPoints([(-44, -30), (44, -30)]).slot2D(10, 4, 90).extrude(5).translate((0, 0, -1)))
    try:
        p = p.cut(wp().workplane(offset=2.1).center(-38, -33).text("B-107", 3.5, 0.6, font="DejaVu Sans", kind="bold", halign="left", valign="center"))
    except Exception:
        pass
    b = Body().add("asa_graphite", p)
    for x, y in corners(41, 31):
        b.add("brass", cyl(2.0, 4.0, x, y, DECK_Z - PLATE_Z - 4.0).cut(cyl(1.25, 4.4, x, y, DECK_Z - PLATE_Z - 4.2)))   # heat-set inserts
    return b


def battery_holder_2():
    h = box(77, 41, 20, 0, 0, 0, 1.5)
    for y in (-10.25, 10.25):
        h = h.cut(cylx(9.6, 68, -34, y, 12))
    h = h.cut(box(68, 34, 10, 0, 0, 13)).cut(box(30, 41.2, 6, 0, 0, 14.5))
    h = h.cut(box(12, 3, 4, 0, 0, 0.0))                                               # wire channel
    b = Body().add("plastic_black", h)
    for y in (-10.25, 10.25):
        b.add("metal", box(0.6, 9.0, 11.0, 35.6, y, 6.5))                              # positive tab
        for k in range(4):                                                             # negative spring
            b.add("metal", cq.Solid.makeTorus(3.6, 0.45, V(-36.8 + k * 1.3, y, 12), V(1, 0, 0)))
        b.add("metal", box(0.6, 9.0, 11.0, -37.2, y, 6.5))
    b.add("wire_red", sweep_wire([(35.6, 6, 2.0), (39, 8, 1.0), (43, 10, 1.0)], 0.75))
    b.add("wire_black", sweep_wire([(-37.2, 6, 2.0), (-40, 8, 1.0), (-43, 10, 1.0)], 0.75))
    return b


def cell_18650():
    b = Body()
    b.add("cell_blue", cylx(9.2, 64.4, -32.5, 0, 0).faces("<X or >X").edges().fillet(0.8))
    b.add("plastic_white", cylx(8.2, 0.4, 31.9, 0, 0))
    b.add("metal", cylx(3.6, 1.2, 32.3, 0, 0).faces(">X").edges().fillet(0.4))
    b.add("metal", cylx(8.4, 0.3, -32.8, 0, 0))
    return b


def perfboard():
    b = box(90, 70, 1.6, 0, 0, 0, 1.0)
    mounts = corners(41, 31)
    for x, y in mounts:
        b = b.cut(cyl(1.6, 4, x, y, -1))
    pts = [(x * 2.54, y * 2.54) for x in range(-17, 18) for y in range(-13, 14)
           if all(math.hypot(x * 2.54 - mx, y * 2.54 - my) > 3.6 for mx, my in mounts)]
    b = b.cut(wp().pushPoints(pts).circle(0.5).extrude(4).translate((0, 0, -1)))
    body = Body().add("fr4", b)
    # header sockets for every module, placed where its pins land
    for key, pins in (("esp", ESP_PINS), ("rs485", RS485_PINS), ("rtc", RTC_PINS), ("boost", MT_PINS), ("charger", TP_PINS)):
        mx, my, mr = LAYOUT[key]
        for n, x, y, a in pins:
            body.merge(female_header(n, x, y, a), L(mx, my, 1.6, mr))
    for x, y in mounts:                                                                # M3 pan screws into the standoffs
        head = cyl(2.75, 2.0, x, y, 1.6).faces(">Z").edges().fillet(0.6)
        head = head.cut(box(0.6, 3.2, 1.0, x, y, 2.8)).cut(box(3.2, 0.6, 1.0, x, y, 2.8))
        body.add("steel", head)
    return body


LAYOUT = dict(esp=(-29.5, 21.0, 180), rs485=(19.0, 24.0, 0), rtc=(-23.0, -4.0, 0), boost=(21.0, 3.5, 0), charger=(-27.0, -24.0, 0),
              fets=(18.0, -22.0, 0), term_probe=(39.5, -10.0, 90), term_temp=(39.5, -24.0, 90))


def harness():
    """Wires on the perfboard (box frame), running under the raised modules."""
    z = DK + 0.8
    runs = [("wire_red", [(-14.4, -30.4), (-4, -32), (6, -29)]), ("wire_black", [(-14.4, -26.2), (-6, -20), (2, -17)]),
            ("wire_red", [(13, -17), (8, -4), (5.4, 9.1)]), ("wire_yellow", [(36.6, 9.1), (40, 2), (39.5, -4.9)]),
            ("wire_green", [(39.5, -24.0), (20, -32), (-20, -12), (-36, 13.4)]),
            ("wire_blue", [(-0.8, 24.0), (10, 30), (30, 34), (44, 20), (39.5, -7.5)]),
            ("wire_white", [(-0.8, 21.4), (12, 27), (28, 31), (41, 18), (39.5, -12.6)])]
    b = Body()
    for fin, pts in runs:
        p3 = [(x, y, z + (3.0 if 0 < i < len(pts) - 1 else 0.0)) for i, (x, y) in enumerate(pts)]
        b.add(fin, sweep_wire(p3, 0.8))
    return b


# ------------------------------------------------------------------ fittings in the bottom wall (local: outer face z = 0, inside +z)
def cable_gland():
    b = Body()
    body = hexp(19, 7, z=-7).faces("<Z").edges().chamfer(0.6)
    thread = grooves(cyl(6.25, BT + 6.0), 6.25, 0.45, BT + 1.0, BT + 6.0, 1.0, 0.5)
    nut = hexp(19, 4, z=BT).union(cyl(9.6, 1.0, z=BT)).faces(">Z").edges().chamfer(0.4)
    dome = cyl(7.6, 9, z=-16)
    dome = flutes(dome, 7.6, 12, 1.0, 0.7, -16, 9).union(wp().sphere(7.6).intersect(cyl(7.6, 7.6, z=-7.6)).translate((0, 0, -16 + 4.0)) if False else cyl(7.2, 1.2, z=-17.2))
    dome = dome.faces("<Z").edges().fillet(0.6)
    b.add("plastic_black", body.union(thread).cut(cyl(3.0, 30, z=-20)))
    b.add("plastic_black", nut.cut(cyl(6.3, 10, z=BT - 1)))
    b.add("plastic_black", dome.cut(cyl(3.0, 30, z=-20)))
    b.add("rubber", cyl(4.0, 1.0, z=-17.6).cut(cyl(2.3, 2, z=-18)))
    b.add("rubber", cyl(8.0, 0.5, z=-0.5).cut(cyl(6.3, 1, z=-0.7)))
    return b


def breather_vent():
    b = Body()
    body = hexp(15, 5, z=-5).faces("<Z").edges().chamfer(0.5)
    cap = cyl(7.0, 4.5, z=-9.5).faces("<Z").edges().fillet(1.2)
    for a in (0, 90):
        cap = cap.cut(box(16, 2.0, 2.0, 0, 0, -8.2).rotate((0, 0, 0), (0, 0, 1), a))
    thread = grooves(cyl(6.0, BT + 5.0), 6.0, 0.4, BT + 0.8, BT + 5.0, 1.0, 0.5)
    b.add("plastic_black", body.union(thread)).add("plastic_white", cap)
    b.add("plastic_black", hexp(15, 3, z=BT).cut(cyl(6.1, 5, z=BT - 1)))
    b.add("plastic_white", cyl(5.0, 0.3, z=-5.3))                                    # ePTFE membrane
    return b


def sp13_connector():
    b = Body()
    socket = cyl(10.0, 2.0, z=-2.0).faces("<Z").edges().chamfer(0.4)
    socket = socket.union(grooves(cyl(6.5, BT + 9.0), 6.5, 0.4, BT + 1.0, BT + 9.0, 1.0, 0.5))
    socket = socket.union(grooves(cyl(6.5, 6.0, z=-8.0), 6.5, 0.4, -7.5, -2.5, 1.0, 0.5))
    b.add("plastic_black", socket).add("plastic_black", hexp(17, 3, z=BT).cut(cyl(6.6, 5, z=BT - 1)))
    coupling = flutes(soft(cyl(9.0, 14.0, z=-22.0), "<Z or >Z", 0.5), 9.0, 30, 0.8, 0.5, -21.0, 12.0)
    plug = cyl(7.5, 22.0, z=-44.0)
    for k in range(6):
        plug = plug.union(box(1.2, 1.0, 14.0, 7.5, 0, -40.0).rotate((0, 0, 0), (0, 0, 1), k * 60))
    relief = cq.Workplane().add(cq.Solid.makeCone(7.0, 4.2, 11.0, V(0, 0, -55.0), V(0, 0, 1)))
    relief = grooves(relief, 7.0, 0.5, -54.0, -45.0, 2.0, 0.8)
    b.add("plastic_black", coupling).add("plastic_black", plug).add("rubber", relief)
    b.add("led_red", cyl(0.8, 0.3, 0, 8.7, -21.9).rotate((0, 8.7, -21.9), (1, 8.7, -21.9), 90) if False else box(1.2, 0.4, 2.0, 0, 9.0, -16.0))
    return b


def desiccant():
    pillow = box(36, 24, 5, 0, 0, 0.5, 4).edges(">Z").fillet(2.0)
    rim = box(40, 28, 0.6, 0, 0, 0, 3)
    return Body().add("silica", pillow.union(rim))


# ------------------------------------------------------------------ sensors and probe guard (local, axis z)
def ec_sensor():
    b = Body()
    body = cyl(15.0, 120.0).faces("<Z or >Z").edges().chamfer(1.0)
    b.add("plastic_black", body)
    b.add("plastic_white", cyl(15.15, 16.0, z=64.0))                                  # label band
    b.add("plastic_black", grooves(cyl(13.35, 18.0, z=120.0), 13.35, 0.7, 121.0, 137.5, 1.8, 0.9))   # 3/4" thread
    b.add("plastic_black", hexp(27.0, 10.0, z=138.0).faces(">Z").edges().chamfer(0.8))
    b.add("plastic_black", flutes(cyl(8.0, 8.0, z=148.0), 8.0, 10, 1.0, 0.6, 148.0, 8.0).faces(">Z").edges().chamfer(0.5))
    b.add("rubber", grooves(cyl(3.6, 14.0, z=156.0), 3.6, 0.4, 157.0, 169.0, 2.4, 1.0))
    cage = cyl(15.0, 30.0, z=-30.0).cut(cyl(12.6, 32.0, z=-31.0))
    for a in (0, 60, 120):
        cage = cage.cut(box(40, 7.0, 18.0, 0, 0, -25.0).rotate((0, 0, 0), (0, 0, 1), a))
    b.add("steel", cage.faces("<Z").edges().chamfer(0.5))
    for k in range(4):
        b.add("graphite", cyl(1.2, 27.0, 6 * math.cos(k * math.pi / 2), 6 * math.sin(k * math.pi / 2), -24.0).faces("<Z").edges().fillet(0.6))
    return b


def ds18b20():
    b = Body()
    probe = cyl(3.0, 50.0).faces("<Z").edges().fillet(1.4)
    for z in (40.0, 44.0):
        probe = probe.cut(cyl(3.5, 0.8, z=z).cut(cyl(2.7, 1.0, z=z - 0.1)))
    b.add("steel", probe).add("rubber", cyl(3.3, 18.0, z=46.0).faces(">Z").edges().chamfer(0.8))
    return b


def level_sensor():
    b = Body()
    body = cyl(13.0, 80.0).faces("<Z").edges().fillet(1.0)
    nose = cyl(13.5, 8.0, z=-8.0).faces("<Z").edges().fillet(1.5)
    for a in range(0, 360, 60):
        nose = nose.cut(cyl(1.6, 20, z=-12).rotate((0, 0, -4), (1, 0, -4), 90).rotate((0, 0, 0), (0, 0, 1), a) if False else
                        box(14, 2.4, 3.0, 8.0, 0, -6.0).rotate((0, 0, 0), (0, 0, 1), a))
    b.add("steel", body).add("steel", nose.cut(cyl(10.0, 6.0, z=-9.0)))
    b.add("plastic_black", flutes(cyl(8.0, 9.0, z=80.0), 8.0, 10, 1.0, 0.6, 80.0, 9.0).faces(">Z").edges().chamfer(0.5))
    b.add("rubber", cyl(3.6, 8.0, z=89.0))
    return b


GT_OD, GT_ID, GT_L, GT_TOP = 60.3, 52.5, 300.0, -260.0
GT_XY = (0.0, -40.0)


def guard_tube_2in():
    t = cyl(GT_OD / 2, GT_L).cut(cyl(GT_ID / 2, GT_L + 2, z=-1)).faces("<Z or >Z").edges().chamfer(0.8)
    for row in range(10):
        z = 30 + row * 24
        for k in range(6):
            a = k * 60 + (30 if row % 2 else 0)
            t = t.cut(cylx(5, 20, GT_OD / 2 - 8, 0, z).rotate((0, 0, 0), (0, 0, 1), a))
    return Body().add("pvc", t)


def sensor_head():
    h = cyl(GT_ID / 2 - 0.2, 16)
    for a in range(0, 360, 90):
        h = h.union(box(1.2, 0.8, 14.0, GT_ID / 2 - 0.2, 0, 1.0).rotate((0, 0, 0), (0, 0, 1), a + 45))      # crush ribs
    h = h.union(cyl(GT_OD / 2 + 3, 4, z=16).faces(">Z").edges().chamfer(0.8))
    h = h.union(cyl(19, 10, z=20).faces(">Z").edges().chamfer(0.6))
    for a in (30, 150, 270):                                                           # gussets from flange to collar
        g = wp("XZ").polyline([(18.5, 20), (29.5, 20), (18.5, 28)]).close().extrude(1.0).translate((0, 0.5, 0))
        h = h.union(g.rotate((0, 0, 0), (0, 0, 1), a))
    h = h.cut(cyl(13.9, 40, z=-5))
    h = h.cut(cyl(20.2, 2.4, z=24.5).cut(cyl(18.6, 3, z=24.3)))
    h = h.union(wp("XZ").center(0, 26).rect(12, 12).extrude(3).translate((0, -24, 0)).edges("|Y").fillet(4))
    h = h.cut(wp("XZ").center(0, 27).circle(2.4).extrude(6).translate((0, -22, 0)))
    for x, y in ((18, 10), (-18, 10), (0, 20)):
        h = h.cut(cyl(2, 30, x, y, -5))
    h = h.cut(cyl(3.2, 30, 18, -12, -5))
    try:
        h = h.cut(wp().workplane(offset=19.6).center(0, -25.5).text("B-403", 3.2, 0.5, font="DejaVu Sans", kind="bold", halign="center", valign="center"))
    except Exception:
        pass
    return Body().add("asa_orange", h)


def hose_clamp():
    band = cyl(19.6, 8.0, z=21.0).cut(cyl(19.05, 8.2, z=20.9))
    housing = box(7.0, 9.0, 9.0, 21.5, 0, 20.5, 1.0).cut(box(5.0, 10, 2.4, 21.5, 0, 23.8)).cut(cyl(19.05, 10, z=20))
    screw = hexp(7.0, 4.0).rotate((0, 0, 0), (1, 0, 0), -90).translate((21.5, 8.5, 25.0))
    return Body().add("steel", band.union(housing).union(screw))


def silt_cap_2in():
    c = cyl(GT_OD / 2 + 3.2, 28).cut(cyl(GT_OD / 2 + 0.25, 28, z=3)).faces("<Z").edges().fillet(2).faces(">Z").edges().chamfer(0.6)
    for k in range(8):
        a = math.radians(k * 45)
        c = c.cut(wp().slot2D(18, 3.4, k * 45).extrude(5).translate((0, 0, -1)).translate((16 * math.cos(a), 16 * math.sin(a), 0)))
    for k in range(12):
        c = c.union(box(1.4, 1.2, 18.0, GT_OD / 2 + 3.6, 0, 6.0).rotate((0, 0, 0), (0, 0, 1), k * 30))   # grip ribs
    return Body().add("asa_orange", c.cut(cyl(5, 5, z=-1)))


def ds18b20_surface():
    return ds18b20().moved(L(ry=90))


# ------------------------------------------------------------------ mounting (world frame; wall plane y = 0)
def wall_plate():
    p = wp("XZ").center(0, 45).rect(150, 112).extrude(WALLPLATE_T).edges("|Y").fillet(8).faces("<Y").edges().chamfer(1.2)
    for x, z in corners(*MOUNT_IN):                                                   # holes for M4 heat-set inserts
        p = p.cut(wp("XZ").center(x, z + 45).circle(2.8).extrude(WALLPLATE_T + 2).translate((0, 1, 0)))
    for x, z in corners(67, 48):                                                      # countersunk concrete-screw holes
        p = p.cut(wp("XZ").center(x, z + 45).circle(3.4).extrude(WALLPLATE_T + 2).translate((0, 1, 0)))
        p = p.cut(cq.Workplane().add(cq.Solid.makeCone(7.4, 3.4, 4.0, V(x, -WALLPLATE_T - 0.01, z + 45), V(0, 1, 0))))
    p = p.cut(wp("XZ").center(0, 45).rect(60, 40).extrude(WALLPLATE_T + 2).translate((0, 1, 0)).edges("|Y").fillet(6))
    try:
        p = p.cut(wp("XZ").workplane(offset=WALLPLATE_T - 0.6).center(0, -5.5).text("SALTBACK  ·  B-501", 5.0, -0.6, font="DejaVu Sans", kind="bold", halign="center", valign="center"))
    except Exception:
        pass
    return Body().add("asa_orange", p)


def concrete_screw():
    s = hexp(10, 4.0).union(cyl(7.0, 1.2, z=4.0))
    shank = grooves(cyl(3.0, 42.0, z=5.2), 3.0, 0.55, 8.0, 46.0, 2.4, 1.0)
    tip = cq.Workplane().add(cq.Solid.makeCone(3.0, 0.6, 4.0, V(0, 0, 47.2), V(0, 0, 1)))
    return Body().add("steel", s.union(shank).union(tip).rotate((0, 0, 0), (1, 0, 0), -90))


def box_screw():
    """M4 pan head inside the box (box frame z = BT on the floor) into a brass insert in the wall plate (z < 0)."""
    head = cyl(4.0, 3.1, z=BT).faces(">Z").edges().fillet(1.2)
    head = head.cut(box(0.9, 5.0, 1.6, 0, 0, BT + 1.8)).cut(box(5.0, 0.9, 1.6, 0, 0, BT + 1.8))
    shank = grooves(cyl(2.0, 10.0, z=-7.5), 2.0, 0.3, -7.0, 2.0, 0.7, 0.35)
    insert = cyl(2.8, 5.7, z=-WALLPLATE_T + 0.2)
    insert = flutes(insert, 2.8, 12, 0.6, 0.3, -WALLPLATE_T + 1.0, 4.0).cut(cyl(1.8, 7, z=-WALLPLATE_T))
    return Body().add("steel", head.union(shank)).add("brass", insert)


def foil_tape():
    return Body().add("foil", box(40, 25, 0.12, 0, 0, 0, 1.5))


def cables():
    y0 = WALL_Y
    probe = Body().add("plastic_black", sweep_wire([(PEN["sp13"], y0, -55), (PEN["sp13"], y0 - 5, -110), (GT_XY[0] - 8, GT_XY[1], GT_TOP + 75),
                                                     (GT_XY[0], GT_XY[1], GT_TOP + 22 + 154)], 3.0))
    probe = Body().add("plastic_black", sweep_wire([(PEN["sp13"], y0, -58), (PEN["sp13"], y0 - 5, -112), (GT_XY[0] - 8, GT_XY[1], GT_TOP + 75),
                                                     (GT_XY[0], GT_XY[1], GT_TOP + 24)], 3.0))
    probe.add("wire_black", sweep_wire([(PEN["air"], y0, -19), (PEN["air"], y0, -27)], 1.9))
    probe.add("wire_black", sweep_wire([(PEN["surface"], y0, -19), (PEN["surface"] + 10, y0 - 12, -40), (PEN["surface"] + 30, -40, 40),
                                        (PEN["surface"] + 30, -40, 118)], 1.9))
    level = Body().add("plastic_black", sweep_wire([(PEN["level"], y0, -19), (PEN["level"] + 6, y0 - 15, -120), (60, -40, GT_TOP - GT_L + 97)], 2.6))
    teth = Body().add("steel", sweep_wire([(0, GT_XY[1] - 27, GT_TOP + 27), (-30, -20, -150), (-67, -9, -3)], 0.75))
    teth.add("metal", box(3.0, 3.0, 7.0, -67 + 2, -9, -9.0, 0.6)).add("metal", box(3.0, 3.0, 7.0, 0, GT_XY[1] - 27, GT_TOP + 30, 0.6))
    return probe, level, teth


# ------------------------------------------------------------------ parts list
ALI = "https://www.aliexpress.us/w/wholesale-{q}.html"
ali = lambda q: ALI.format(q=q.replace(" ", "-"))
SUBS = {"B-100": "Enclosure", "B-200": "Electronics", "B-300": "Power", "B-400": "Sensors & probe guard", "B-500": "Mounting"}


def P(pn, key, name, sub, kind, material, build, locs, color, qty=1, low=0.0, high=0.0, buy=None, search=None, note="", explode=(0, 0, 0),
      printed=False, optional=False, added=False):
    return dict(pn=pn, key=key, name=name, sub=sub, kind=kind, material=material, build=build, locs=locs, color=color, qty=qty, low=low,
                high=high, buy=buy or (ali(search) if search else None), search=search, note=note, explode=explode, printed=printed,
                optional=optional, added=added)


def at(key, z, extra=0):
    x, y, r = LAYOUT[key]
    return in_box(x, y, z, r + extra)


PARTS = [
    P("B-101", "box_base", "Junction box, IP67 ABS 115 x 90 x 55 (base)", "B-100", "Purchased", "ABS", junction_box_base, [in_box()], "abs_grey",
      low=4, high=6, search="IP67 ABS waterproof junction box 115x90x55",
      note="Drill five holes in the bottom wall: 12.2 mm vent, 13.2 mm SP13, three 12.5 mm PG7. Measure your box: sizes vary by seller."),
    P("B-102", "box_lid", "Junction box lid, gasket and screws", "B-100", "Purchased", "ABS", junction_box_lid, [in_box(z=BZ_BASE)], "abs_white",
      note="Comes with the box, with its gasket and four captive screws.", explode=(0, -120, 0)),
    P("B-103", "cable_gland", "Cable gland, PG7", "B-100", "Purchased", "Nylon", cable_gland, [world(PEN[k], WALL_Y, 0) for k in ("air", "surface", "level")],
      "plastic_black", qty=3, low=1, high=1.5, search="PG7 cable gland nylon",
      note="Two for the DS18B20 cables, one for the optional level sensor (keep it plugged until then).", explode=(0, 0, -40)),
    P("B-104", "breather_vent", "Breather vent, ePTFE M12", "B-100", "Purchased", "PA + ePTFE", breather_vent, [world(PEN["vent"], WALL_Y, 0)],
      "plastic_white", low=1, high=2, search="ePTFE breather vent M12 waterproof", note="Stops the box pumping in wet air as it warms and cools.", explode=(0, 0, -40)),
    P("B-105", "sp13_connector", "SP13 waterproof connector, 4 pin (socket + plug)", "B-100", "Purchased", "Nylon + brass", sp13_connector,
      [world(PEN["sp13"], WALL_Y, 0)], "plastic_black", low=2, high=3, search="SP13 waterproof connector 4 pin",
      note="Socket in the bottom wall, plug on the probe cable: the probe unplugs without opening the box.", explode=(0, 0, -55)),
    P("B-106", "desiccant", "Silica gel packet, 5 g", "B-100", "Purchased", "Silica gel", desiccant, [in_box(36, -6, PLATE_Z + 2.5)], "silica",
      low=1, high=1.5, search="silica gel packets 5g", explode=(0, -60, 0)),
    P("B-107", "mounting_plate", "Mounting plate", "B-100", "3D printed", "ASA", mounting_plate, [in_box(z=PLATE_Z)], "asa_graphite", printed=True, low=1, high=1,
      note="Screws to the box's floor bosses; locates the battery holder and carries the perfboard on four posts with M3 heat-set inserts.",
      explode=(0, -70, 0), added=True),
    P("B-201", "esp32_c3", "ESP32-C3 SuperMini", "B-200", "Purchased", "PCB", esp32c3_supermini, [at("esp", MOD_Z)], "pcb_black",
      low=2, high=3, search="ESP32-C3 SuperMini", note="Remove the red power LED (draws about 2 mA all the time).", explode=(0, -170, 0)),
    P("B-202", "rs485", "TTL to RS485 module, auto direction, 3.3 V", "B-200", "Purchased", "PCB", rs485_module, [at("rs485", MOD_Z)], "pcb_blue",
      low=1, high=2, search="TTL to RS485 module automatic flow control 3.3V", explode=(0, -170, 0)),
    P("B-203", "ds3231", "DS3231 real-time clock (ZS-042)", "B-200", "Purchased", "PCB", ds3231_zs042, [at("rtc", MOD_Z)], "pcb_blue",
      low=1, high=2, search="DS3231 RTC module", note="With a plain CR2032: remove the charging resistor (or diode) and the power LED.", explode=(0, -170, 0)),
    P("B-204", "mt3608", "MT3608 boost converter", "B-200", "Purchased", "PCB", mt3608_module, [at("boost", MOD_Z)], "pcb_blue",
      low=0.5, high=1, search="MT3608 boost converter module", note="Set it to 12 V with a multimeter BEFORE connecting the probe.", explode=(0, -170, 0)),
    P("B-205", "tp4056", "TP4056 USB-C charger with protection", "B-200", "Purchased", "PCB", tp4056_module, [at("charger", MOD_Z)], "pcb_blue",
      low=0.5, high=1, search="TP4056 type-C charger module protection", note="Charge only indoors, above 0 °C.", explode=(0, -170, 0)),
    P("B-206", "power_switches", "Power switches: 2 x AO3401 + 1 x 2N7002 + resistors", "B-200", "Purchased", "SOT-23 parts", power_switches,
      [at("fets", DK)], "pcb_green", low=1.5, high=2.5, search="AO3401 P-channel MOSFET",
      note="One AO3401 switches the probe's 12 V supply (driven through the 2N7002), one switches the 3.3 V sensor rail.", explode=(0, -130, 0)),
    P("B-207", "perfboard", "Perfboard 9 x 7 cm, header sockets, M3 screws", "B-200", "Purchased", "FR4", perfboard, [in_box(z=DECK_Z)], "fr4",
      low=2.5, high=4, search="perfboard 9x7 double sided", note="Holds every module on header sockets, so modules can be swapped.", explode=(0, -100, 0)),
    P("B-208", "screw_terminals", "Screw terminals, 5.08 mm, 4 pin", "B-200", "Purchased", "PA + brass", lambda: screw_terminal(4),
      [at("term_probe", DK), at("term_temp", DK)], "terminal_green", qty=2, low=0.5, high=1, search="5.08mm PCB screw terminal",
      note="Probe and temperature wires land here, so nothing outside is soldered to the board.", explode=(0, -130, 0), added=True),
    P("B-209", "harness", "Wiring, 22 AWG silicone", "B-200", "Purchased", "Silicone + copper", harness, [in_box()], "wire_red", low=0, high=0,
      note="Part of the build supplies. Runs on the perfboard under the raised modules.", explode=(0, -100, 0), added=True),
    P("B-301", "battery_holder", "18650 holder, 2 slot parallel", "B-300", "Purchased", "PP", battery_holder_2, [in_box(0, 10, PLATE_Z + 2.5)], "plastic_black",
      low=1, high=1.5, search="18650 battery holder 2 slot parallel", explode=(0, -40, -70)),
    P("B-302", "cell_18650", "18650 cell (Samsung 35E or Molicel)", "B-300", "Buy locally", "Li-ion", cell_18650,
      [in_box(0, y, PLATE_Z + 2.5 + 12) for y in (-0.25, 20.25)], "cell_blue", qty=2, low=10, high=14, buy="https://www.18650batterystore.com/",
      note="Buy from a real battery store: AliExpress cells are often fake capacity. Charge both to the same voltage before paralleling.", explode=(0, -60, -80)),
    P("B-401", "ec_sensor", "RS485 conductivity + temperature sensor", "B-400", "Purchased", "ABS + graphite / 316L", ec_sensor,
      [world(GT_XY[0], GT_XY[1], GT_TOP - 150)], "plastic_black", low=35, high=60, search="RS485 conductivity sensor EC temperature water Modbus",
      note="4-electrode or graphite, IP68, highest range (0-100 or 0-200 mS/cm), Modbus RTU, 5-24 V. Shape drawn is typical: measure yours.", explode=(0, 0, 80)),
    P("B-402", "guard_tube", "Guard tube, 2\" PVC, drilled", "B-400", "Cut and drilled", "PVC", guard_tube_2in, [world(GT_XY[0], GT_XY[1], GT_TOP - GT_L)], "pvc",
      low=6, high=10, buy="https://www.homedepot.com/s/2%20in%20pvc%20pipe%20schedule%2040",
      note="300 mm of schedule 40, 60 holes of 10 mm. Keeps leaves and grit off the electrodes.", explode=(0, 0, -60), added=True),
    P("B-403", "sensor_head", "Sensor head", "B-400", "3D printed", "ASA", sensor_head, [world(GT_XY[0], GT_XY[1], GT_TOP - 16)], "asa_orange", printed=True,
      low=1, high=1, note="Plugs into the tube; the sensor hangs from it by its own shoulder. Hose clamp around the collar.", explode=(0, 0, 80), added=True),
    P("B-411", "hose_clamp", "Hose clamp, stainless, 32-50 mm", "B-400", "Hardware store", "Stainless", hose_clamp, [world(GT_XY[0], GT_XY[1], GT_TOP - 16)], "steel",
      low=1, high=2, note="Clamps the sensor head's collar around the sensor's thread.", explode=(0, 0, 110), added=True),
    P("B-404", "silt_cap", "Silt cap", "B-400", "3D printed", "ASA", silt_cap_2in, [world(GT_XY[0], GT_XY[1], GT_TOP - GT_L - 3)], "asa_orange", printed=True,
      low=1, high=1, note="Slots let silt wash out; ribs give grip.", explode=(0, 0, -140), added=True),
    P("B-405", "ds18b20_air", "DS18B20 probe, air", "B-400", "Purchased", "Stainless", ds18b20, [world(PEN["air"], WALL_Y, -95)], "steel",
      low=2, high=2.5, search="DS18B20 waterproof stainless probe 1m", note="From the 5-pack. Hangs in the air of the basin, out of the water.", explode=(0, 0, -30)),
    P("B-406", "ds18b20_surface", "DS18B20 probe, grate surface", "B-400", "Purchased", "Stainless", ds18b20_surface,
      [world(PEN["surface"] + 30, -40, 140)], "steel", low=0, high=0, note="Second probe from the 5-pack, taped flat under the grate with aluminium tape.",
      explode=(0, 0, 40)),
    P("B-407", "foil_tape", "Aluminium foil tape", "B-400", "Hardware store", "Aluminium", foil_tape, [world(PEN["surface"] + 30, -40, 143.1)], "foil",
      low=2, high=3, note="Holds the surface probe on the grate and spreads heat to it.", explode=(0, 0, 40), added=True),
    P("B-408", "level_sensor", "RS485 level sensor 0-1 m (optional)", "B-400", "Purchased", "316L", level_sensor, [world(60, -40, GT_TOP - GT_L + 8)], "steel",
      low=30, high=50, search="RS485 water level sensor pressure 0-1m", optional=True,
      note="Optional. Measures how much water flows, so load = concentration x volume. Shares the RS485 bus at Modbus address 2.", explode=(80, 0, -40)),
    P("B-501", "wall_plate", "Wall plate", "B-500", "3D printed", "ASA", wall_plate, [world()], "asa_orange", printed=True, low=1, high=1,
      note="Screw this to the basin wall; the box screws to it with four M4 screws into heat-set inserts.", explode=(0, 60, 0), added=True),
    P("B-502", "concrete_screw", "Concrete screw 6 x 45 mm", "B-500", "Hardware store", "Stainless", concrete_screw,
      [world(x, -WALLPLATE_T - 5.2, z + 45) for x, z in corners(67, 48)], "steel", qty=4, low=2, high=3, explode=(0, 90, 0), added=True),
    P("B-503", "box_screw", "M4 x 12 pan-head + brass heat-set insert", "B-500", "Hardware store", "Stainless + brass", box_screw,
      [in_box(x, y, 0) for x, y in corners(*MOUNT_IN)], "steel", qty=4, low=1, high=1.5, explode=(0, -40, 0), added=True),
]
EXTRA = [
    P("B-409", "probe_cables", "Probe cable + DS18B20 leads", "B-400", "Purchased", "PVC / silicone", None, [world()], "plastic_black",
      note="The sensor's own cable, fitted with the SP13 plug; DS18B20 leads come through the PG7 glands."),
    P("B-410", "level_cable", "Level sensor cable (optional)", "B-400", "Purchased", "PVC", None, [world()], "plastic_black", optional=True),
    P("B-504", "tether", "Stainless tether, 1.5 mm wire rope + ferrules", "B-500", "Hardware store", "Stainless", None, [world()], "steel", low=4, high=6,
      note="From the sensor head to a wall-plate screw: carries the tube's weight, never the cable.", added=True),
]
ALL = PARTS + EXTRA


def compound(shapes):
    return shapes[0] if len(shapes) == 1 else cq.Compound.makeCompound(shapes)


def body_assembly(body, name, loc=None):
    a = cq.Assembly(name=name, loc=loc) if loc is not None else cq.Assembly(name=name)
    for fin, shapes in body.items():
        if shapes:
            a.add(compound(shapes), name=f"{name}~{fin}", color=cq.Color(*FIN[fin], 1.0))
    return a


def fused(body):
    shapes = [s for v in body.values() for s in v]
    solid = shapes[0]
    try:
        for s in shapes[1:]:
            solid = solid.fuse(s)
        solid = solid.clean()
        if not solid.isValid():
            raise ValueError
    except Exception:
        solid = compound(shapes)
    return solid


def viewer_glb(path):
    """Compress the GLB for the web viewer with gltfpack (meshopt + quantisation, node names and extras kept).
    The downloadable GLB in out-b/ stays plain glTF so any tool opens it. Set GLTFPACK=/path/to/gltfpack, or have it on PATH
    (npm install gltfpack); without it the plain GLB is used."""
    import os, shutil, subprocess, tempfile
    exe = os.environ.get("GLTFPACK") or shutil.which("gltfpack")
    if not exe:
        print("gltfpack not found: the viewer gets the uncompressed GLB")
        return path.read_bytes()
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "packed.glb"
        subprocess.run([exe, "-i", str(path), "-o", str(out), "-cc", "-kn", "-km", "-ke"], check=True, capture_output=True)
        return out.read_bytes()


def main(only=None):
    for d in ("step", "stl"):
        (OUT / d).mkdir(parents=True, exist_ok=True)
    assy = cq.Assembly(name="saltback_node")
    meta = []
    probe_c, level_c, tether_c = cables()
    for p in ALL:
        body = {"probe_cables": probe_c, "level_cable": level_c, "tether": tether_c}.get(p["key"]) or p["build"]()
        stem = f"{p['pn']}_{p['key']}"
        names = [p["pn"] if len(p["locs"]) == 1 else f"{p['pn']}-{i + 1}" for i in range(len(p["locs"]))]
        for name, loc in zip(names, p["locs"]):
            assy.add(body_assembly(body, name), name=name, loc=loc)
        body_assembly(body, p["pn"]).export(str(OUT / "step" / f"{stem}.step"))
        solid = fused(body)
        out_stl = solid
        if p["key"] == "sensor_head":
            out_stl = solid.rotate(V(0, 0, 0), V(1, 0, 0), 180)
        if p["key"] == "wall_plate":
            out_stl = solid.rotate(V(0, 0, 0), V(1, 0, 0), 90)
        bb0 = out_stl.BoundingBox()
        cq.exporters.export(cq.Workplane().add(out_stl.translate(V(0, 0, -bb0.zmin))), str(OUT / "stl" / f"{stem}.stl"), tolerance=0.05, angularTolerance=0.15)
        shapes = [s for v in body.values() for s in v]
        bb = compound(shapes).BoundingBox()
        vol_step = sum(s.Volume() for s in shapes) / 1000.0
        vol_stl = solid.Volume() / 1000.0
        n_solids = sum(len(s.Solids()) for s in shapes)
        meta.append({k: p[k] for k in ("pn", "key", "name", "sub", "kind", "material", "qty", "buy", "search", "note", "printed", "optional", "added")} | {
            "subName": SUBS[p["sub"]], "color": "#%02x%02x%02x" % tuple(round(c * 255) for c in FIN[p["color"]]), "finishes": sorted(body.keys()),
            "usd": round((p["low"] + p["high"]) / 2, 1), "usd_low": p["low"], "usd_high": p["high"],
            "size_mm": [round(bb.xlen, 1), round(bb.ylen, 1), round(bb.zlen, 1)], "volume_cm3": round(vol_stl, 2), "volume_step_cm3": round(vol_step, 2),
            "mass_g": round(vol_stl * DENS[p["material"]], 1) if p["material"] in DENS else None, "explode": list(p["explode"]), "nodes": names,
            "solids": n_solids, "files": {"step": f"{GH}/step/{stem}.step", "stl": f"{GH}/stl/{stem}.stl"}})
        print(f"{p['pn']} {p['name'][:46]:46s} bodies={n_solids:4d} finishes={len(body):2d} {bb.xlen:6.1f} x {bb.ylen:6.1f} x {bb.zlen:6.1f}", flush=True)
    assy.export(str(OUT / "saltback-node.step"))
    assy.export(str(OUT / "saltback-node.glb"), tolerance=0.08, angularTolerance=0.3)
    fix_glb(OUT / "saltback-node.glb", meta, rev="B")
    total = round(sum(m["usd"] for m in meta if not m["optional"]))
    data = {"name": "Saltback drain node", "rev": "B", "title": "Rev B · low-cost build", "units": "mm", "total_usd": total, "subassemblies": SUBS, "parts": meta,
            "finishes": {k: "#%02x%02x%02x" % tuple(round(c * 255) for c in v) for k, v in FIN.items()},
            "assembly": {"step": f"{GH}/saltback-node.step", "glb": f"{GH}/saltback-node.glb"},
            "drawings": "https://saltback.netlify.app/device/drawings/",
            "tree": "https://github.com/pingusbot67-wq/diamond-challenge-stuff/tree/claude/clever-fermi-0by41q/saltback/device/out-b"}
    (OUT / "parts.json").write_text(json.dumps(data, indent=1))
    vb = ROOT / "viewer" / "b"
    vb.mkdir(parents=True, exist_ok=True)
    (vb / "node-glb.js").write_text("/* Generated by device/cad/node_b.py: the assembly GLB, meshopt-compressed for the web viewer. */\nexport const GLB = \""
                                    + base64.b64encode(viewer_glb(OUT / "saltback-node.glb")).decode() + "\";\n")
    (vb / "parts.js").write_text("/* Generated by device/cad/node_b.py. */\nexport const NODE = " + json.dumps(data) + ";\n")
    (ROOT.parent / "web" / "device" / "parts-data.js").write_text("/* Generated by device/cad/node_b.py. */\nwindow.SaltbackNode = " + json.dumps(data) + ";\n")
    print(f"{len(meta)} part numbers, about ${total} per node (not counting optional parts). Wrote {OUT}")


if __name__ == "__main__":
    main()
