"""Generate the 3D-printable shell (base + lid) for the Coastal MSP keypad console.

Run:  python hardware/shell/make_shell.py      -> writes shell_base.stl and shell_lid.stl
Only needs numpy. Change the measurements below, re-run, and re-print.

All sizes in millimetres. Default values are TYPICAL sizes of the hackpack parts:
measure yours and edit before printing the final version.

How it builds shapes: every part is "outer boxes minus cut-out boxes". The space is split
into a grid at every box edge, each grid cell is kept or removed, and only the outside faces
are written — so the STL is always watertight (no slicer repair needed).
"""
import os
import struct

import numpy as np

# ---------------- MEASUREMENTS (edit these after measuring) ----------------
WALL = 2.5            # wall + floor thickness
CLEAR = 0.3           # fit gap between lid lip and base walls (per side)

# Inside space of the base — must fit a half breadboard (~83 x 55 x 10) with the
# ESP32-S3-DevKitC-1 (~63-69 x 26) plugged in, plus room for wires and keypad pins.
INNER_L = 110         # inside length
INNER_W = 70          # inside width
INNER_H = 38          # inside height (floor to top edge)

# USB slot on the LEFT short wall. The DevKitC-1 has TWO USB-C ports side by side,
# so the slot is wide. Put the board's USB end against this wall.
USB_W = 30            # slot width
USB_Z0 = 9            # slot bottom, measured from the outside bottom
USB_H = 14            # slot height

# Cable slot on the RIGHT short wall (servo / sensor wires to the outside)
CABLE_W = 16
CABLE_Z0 = 6
CABLE_H = 8

# Lid
LID_T = 2.5           # lid plate thickness
LIP_H = 6             # lip that drops into the base (keeps the lid in place)
LIP_T = 2.0           # lip wall thickness

# Lid cut-outs, positions seen FROM ABOVE: x = along the length (0 = USB end),
# y = across the width (0 = front edge). (x_centre, y_centre, size_x, size_y)
KEYPAD_WINDOW = (57.5, 46, 79, 21)   # 4 keycaps at 19.05 mm pitch -> ~78 x 20 opening
LED_HOLES = [(18, 16, 5.4, 5.4),     # 5 mm LED (e.g. green = OK)
             (30, 16, 5.4, 5.4)]     # 5 mm LED (e.g. red = high risk)
SERVO_SLOT = (92, 16, 23.0, 12.6)    # SG90 micro servo body (optional flag)
# ---------------------------------------------------------------------------

OUT_L = INNER_L + 2 * WALL
OUT_W = INNER_W + 2 * WALL
OUT_H = INNER_H + WALL


def box(x0, x1, y0, y1, z0, z1):
    return (min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), min(z0, z1), max(z0, z1))


def centred(xc, yc, sx, sy, z0, z1):
    return box(xc - sx / 2, xc + sx / 2, yc - sy / 2, yc + sy / 2, z0, z1)


def inside(p, b):
    return b[0] < p[0] < b[1] and b[2] < p[1] < b[3] and b[4] < p[2] < b[5]


def build(adds, cuts):
    """Return triangles of (union of adds) minus (union of cuts), watertight."""
    xs = sorted({v for b in adds + cuts for v in b[0:2]})
    ys = sorted({v for b in adds + cuts for v in b[2:4]})
    zs = sorted({v for b in adds + cuts for v in b[4:6]})
    nx, ny, nz = len(xs) - 1, len(ys) - 1, len(zs) - 1
    filled = np.zeros((nx, ny, nz), dtype=bool)
    for i in range(nx):
        for j in range(ny):
            for k in range(nz):
                c = ((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2, (zs[k] + zs[k + 1]) / 2)
                filled[i, j, k] = any(inside(c, b) for b in adds) and not any(inside(c, b) for b in cuts)

    def f(i, j, k):
        return 0 <= i < nx and 0 <= j < ny and 0 <= k < nz and filled[i, j, k]

    tris = []

    def quad(a, b, c, d):        # counter-clockwise seen from outside
        tris.append((a, b, c))
        tris.append((a, c, d))

    for i in range(nx):
        for j in range(ny):
            for k in range(nz):
                if not filled[i, j, k]:
                    continue
                x0, x1, y0, y1, z0, z1 = xs[i], xs[i + 1], ys[j], ys[j + 1], zs[k], zs[k + 1]
                if not f(i - 1, j, k): quad((x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0))
                if not f(i + 1, j, k): quad((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1))
                if not f(i, j - 1, k): quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1))
                if not f(i, j + 1, k): quad((x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0))
                if not f(i, j, k - 1): quad((x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0))
                if not f(i, j, k + 1): quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))
    return tris


def write_stl(path, tris):
    with open(path, "wb") as fh:
        fh.write(b"Coastal MSP shell".ljust(80, b" "))
        fh.write(struct.pack("<I", len(tris)))
        for a, b, c in tris:
            a, b, c = np.array(a), np.array(b), np.array(c)
            n = np.cross(b - a, c - a)
            n = n / (np.linalg.norm(n) or 1)
            fh.write(struct.pack("<12fH", *n, *a, *b, *c, 0))


def make_base():
    adds = [box(0, OUT_L, 0, OUT_W, 0, OUT_H)]
    cuts = [
        box(WALL, OUT_L - WALL, WALL, OUT_W - WALL, WALL, OUT_H + 1),                           # hollow inside
        box(-1, WALL + 1, OUT_W / 2 - USB_W / 2, OUT_W / 2 + USB_W / 2, USB_Z0, USB_Z0 + USB_H),  # USB slot
        box(OUT_L - WALL - 1, OUT_L + 1, OUT_W / 2 - CABLE_W / 2, OUT_W / 2 + CABLE_W / 2,
            CABLE_Z0, CABLE_Z0 + CABLE_H),                                                       # cable slot
    ]
    return build(adds, cuts)


def make_lid():
    """Printed TOP-FACE-DOWN (lip pointing up) so it needs no supports.
    Cut-outs are mirrored in x here so they are in the right place once you flip it over."""
    lo = WALL + CLEAR                     # lip outer edge
    adds = [
        box(0, OUT_L, 0, OUT_W, 0, LID_T),                                   # plate
        box(lo, OUT_L - lo, lo, OUT_W - lo, LID_T, LID_T + LIP_H),           # lip block
    ]
    li = lo + LIP_T
    cuts = [box(li, OUT_L - li, li, OUT_W - li, LID_T, LID_T + LIP_H + 1)]   # hollow the lip into a ring
    for (xc, yc, sx, sy) in [KEYPAD_WINDOW, SERVO_SLOT] + LED_HOLES:
        cuts.append(centred(OUT_L - xc, yc, sx, sy, -1, LID_T + LIP_H + 1))  # mirrored x
    return build(adds, cuts)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    base, lid = make_base(), make_lid()
    write_stl(os.path.join(here, "shell_base.stl"), base)
    write_stl(os.path.join(here, "shell_lid.stl"), lid)
    print(f"Outside size: {OUT_L:.1f} x {OUT_W:.1f} x {OUT_H + LID_T:.1f} mm (with lid)")
    print(f"shell_base.stl: {len(base)} triangles | shell_lid.stl: {len(lid)} triangles")
