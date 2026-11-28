# 3D-printed shell (v1: rough fit)

The shell is a box (`shell_base.stl`) plus a lid (`shell_lid.stl`). Outside size is about 115 × 75 × 43 mm.
There's no code in these parts; they just hold the electronics.

## What goes where
- **Inside the base:** half breadboard (~83 × 55 mm) with the ESP32-S3-DevKitC-1 plugged in.
  Put the board's **USB end against the left wall** (the wide slot fits both USB-C ports).
- **Right wall slot:** a way out for servo or sensor wires.
- **Lid, seen from above:**
  - Big window (79 × 21 mm): the 4 keycaps poke through. Mount the keypad under the lid.
  - 2 small square holes (front left): 5 mm LEDs (optional).
  - Slot (front right): SG90 micro servo for a "risk flag" (optional).

## Printing (Bambu P1S, Bambu Studio)
- Print the **base open side up** and the **lid top-face down** (lip pointing up). The file is already
  oriented this way, so neither part needs supports.
- 0.2 mm layers, 15% infill. Expect roughly 1.5–3 h for both parts.

## Before the final print: measure and edit
These are typical part sizes, not measured ones. Measure your keypad and breadboard, edit the numbers
at the top of `make_shell.py`, then run:
```bash
python hardware/shell/make_shell.py
```
The most important measurement is `KEYPAD_WINDOW`: the area covered by the 4 keycaps (length × width).
