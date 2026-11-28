"""Virtual bin: an animated servo dial showing exactly what the servo is told to do.
Works with no hardware (simulation) and mirrors the real servo when the ESP32 is connected.

How to read it: the arm is the servo horn. 90 deg (straight up) = slope level.
Each bin sits around the dial at its angle from config.BINS. When the app sorts an item,
the arm swings from level to that bin's angle, holds, and swings back - the same
sequence smart_bin.ino performs on the real servo.
"""
import math

import streamlit.components.v1 as components

import config

CX, CY = 220, 214        # dial centre (servo pivot)
ARM = 128                # arm length
RING = 186               # where the bin labels sit
SEGMENT_S = 1.4          # seconds per bin: swing out, hold, swing back (about the real DROP_MS + travel)


def _pt(angle: float, r: float):
    """Point at `angle` degrees (0 = right, 90 = up, 180 = left) and radius r from the pivot."""
    a = math.radians(angle)
    return CX + r * math.cos(a), CY - r * math.sin(a)


def render(angles, highlight=None, live=False, seq=0):
    """Draw the dial and animate the arm through `angles` (each: level -> angle -> hold -> level)."""
    home = config.HOME_ANGLE
    values = [home]
    for a in angles:
        values += [a, a, home]                       # swing out, hold, swing back
    n = len(values)
    if n > 1:
        key_times = ";".join(f"{i / (n - 1):.3f}" for i in range(n))
        rot = ";".join(f"{-v} {CX} {CY}" for v in values)   # SVG rotate: negative = counter-clockwise
        dur = SEGMENT_S * len(angles)
        anim = (f"<animateTransform attributeName='transform' type='rotate' values='{rot}' "
                f"keyTimes='{key_times}' dur='{dur:.1f}s' fill='freeze' begin='0s'/>")
    else:
        anim = ""

    bins_svg = []
    for name, ang in config.BINS.items():
        x, y = _pt(ang, RING)
        on = name == highlight
        fill = "#2e7d32" if on else "#ffffff"
        ink = "#ffffff" if on else "#333333"
        bins_svg.append(
            f"<g><rect x='{x - 40:.0f}' y='{y - 16:.0f}' width='80' height='32' rx='8' fill='{fill}' "
            f"stroke='#2e7d32' stroke-width='1.5'/>"
            f"<text x='{x:.0f}' y='{y - 1:.0f}' text-anchor='middle' font-size='13' font-weight='600' fill='{ink}'>"
            f"{name.capitalize()}</text>"
            f"<text x='{x:.0f}' y='{y + 12:.0f}' text-anchor='middle' font-size='10.5' fill='{ink}'>{ang}°</text></g>")
        tx, ty = _pt(ang, ARM + 10)                  # tick mark on the dial
        bins_svg.append(f"<circle cx='{tx:.0f}' cy='{ty:.0f}' r='3' fill='#2e7d32'/>")

    hx, hy = _pt(home, ARM + 10)
    status = ("LIVE: the real servo is moving the same way" if live
              else "SIMULATED: no ESP32 connected, showing what the servo would do")
    status_col = "#2e7d32" if live else "#b26a00"

    html = f"""
<!-- run {seq} -->
<div style="font-family: sans-serif;">
<svg viewBox="0 0 440 250" width="100%" style="max-width:520px">
  <path d="M {CX - ARM - 10} {CY} A {ARM + 10} {ARM + 10} 0 0 1 {CX + ARM + 10} {CY}"
        fill="none" stroke="#cccccc" stroke-width="2"/>
  <line x1="{CX - ARM - 30}" y1="{CY}" x2="{CX + ARM + 30}" y2="{CY}" stroke="#999999" stroke-width="1"/>
  <circle cx="{hx:.0f}" cy="{hy:.0f}" r="3" fill="#999999"/>
  <text x="{hx:.0f}" y="{hy - 10:.0f}" text-anchor="middle" font-size="10.5" fill="#777777">{home}° level</text>
  {''.join(bins_svg)}
  <g transform="rotate({-home} {CX} {CY})">
    <line x1="{CX}" y1="{CY}" x2="{CX + ARM}" y2="{CY}" stroke="#1565c0" stroke-width="10" stroke-linecap="round"/>
    {anim}
  </g>
  <circle cx="{CX}" cy="{CY}" r="12" fill="#1565c0"/>
  <text x="{CX}" y="{CY + 30}" text-anchor="middle" font-size="11" fill="#555555">servo pivot (GPIO 18)</text>
</svg>
<div style="font-size:12px;color:{status_col};margin-top:2px;">{status}</div>
</div>"""
    components.html(html, height=300)
