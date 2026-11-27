# How the hardware connects to the app

Search the code for `[HW]` to see every line that's part of this chain.

```
[ 4-key keypad / conductive pads ]
        │  wires to GPIO 4, 5, 6, 7
        ▼
[ ESP32-S3-DevKitC-1 ]  firmware/keypad_hid/keypad_hid.ino
        │  reads the keys, debounces, types '1'-'4' as a USB keyboard
        ▼  USB cable (native "USB" port)
[ Laptop ]  sees an ordinary keyboard, so no drivers are needed
        │
        ▼
[ Browser: Streamlit page ]  ui/keyboard.py
        │  JavaScript catches the key and clicks the button labelled "[1] …" to "[4] …"
        ▼
[ app.py ]  config.KEYMAP decides what each key does
        ├─ 1 → toggle_layer("conservation")  → map redraws (ui/map_view.py)
        ├─ 2 → toggle_layer("shipping")      → map redraws
        ├─ 3 → toggle_layer("waste")         → map redraws
        └─ 4 → run_analysis()                → services/ai_service.py → AI insights panel
```

## Files and their hardware role

| File | Touches hardware? | Role |
|------|-------------------|------|
| `firmware/keypad_hid/keypad_hid.ino` | **Yes, runs on the board** | Reads keys/pads and sends key presses over USB |
| `config.py` (`KEYMAP`) | **Yes, mapping** | Which key does what. Must match `KEYS[]` in the firmware |
| `ui/keyboard.py` | **Yes, receiver** | Catches the key presses in the browser and clicks the matching button |
| `app.py` (buttons + actions) | **Yes, actions** | What happens when a key is pressed |
| `ui/map_view.py` | Indirect | Draws whichever layers keys 1–3 turned on |
| `services/ai_service.py` | Indirect | Runs when key 4 is pressed |
| `services/msp_analyzer.py`, `services/cv_processor.py`, `schemas.py` | No | Pure analysis |

## Changing a key
1. Firmware: change `KEYS[]` (what the board types).
2. App: change the matching entry in `config.KEYMAP`.
Both must use the same character.

## Physical builds (FabLab, Saturday 9am–5:30pm)
- **Enclosure** (3D print or acrylic): a box with key holes and a USB cable exit. Label the keys 🌿 🚢 🗑 ✨.
- **Coastline console** (acrylic + bender): a slanted stand with an engraved coastline, with each key placed over its area.
- **Touch-pad map** (copper tape, soldering): set `USE_TOUCH = true` and wire each pad to GPIO 4–7.
  Don't touch the pads for 1 second after power-up while they calibrate. Keep the mechanical keypad as a backup.
