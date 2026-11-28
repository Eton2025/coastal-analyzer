# How the hardware connects to the app (Smart Coastal Bin)

Search the code for `[HW]` to see every line that's part of this chain.

```
 ITEM placed on slope
      │
      ├─▶ IR "Avoid" sensor (GPIO 8) ─┐
      │                               ├─▶ ESP32 types '1' as a USB KEYBOARD
 4-key keypad (GPIO 4-7) ─────────────┘     ('2'/'3'/'4' = manual sort)
                                                    │  USB cable ("USB" port)
                                                    ▼
 Laptop: browser ─ ui/keyboard.py clicks "[1] Scan item"
          app.py → services/classifier.py: webcam photo → material (Teachable Machine / llava)
                 → config.BINS: material → angle (e.g. plastic 30°)
                 → services/serial_link.py sends "A30\n" ──▶ same USB cable (serial)
                                                    │
                                                    ▼
 ESP32 (firmware/smart_bin/smart_bin.ino): servo on GPIO 18 tilts slope to 30°,
 waits 1.2 s for the item to slide into the bin, returns to level (90°), replies "OK 30"
```

## Wiring (ESP32-S3-DevKitC-1)

| Part | Pins |
|---|---|
| Keypad keys 1–4 | each key: GPIO 4 / 5 / 6 / 7 ↔ GND |
| IR "Avoid" sensor (37-in-1 kit) | VCC → 3V3, GND → GND, OUT → GPIO 8 |
| SG90 servo | brown → GND, red → 5V, orange → GPIO 18 |

Get a Fabrication Assistant to check the wiring before powering up (FabLab rule).

## Flashing
Open `firmware/smart_bin/smart_bin.ino` in Arduino IDE. Settings are at the top of the file:
ESP32S3 Dev Module, USB Mode = USB-OTG (TinyUSB), **USB CDC On Boot = Enabled**,
install the **ESP32Servo** library. Upload over the "USB" port.

## Files and their hardware role

| File | Hardware role |
|---|---|
| `firmware/smart_bin/smart_bin.ino` | **Runs on the board**: keypad + IR → keystrokes; serial angle → servo |
| `config.py` (`KEYMAP`, `BINS`, `HOME_ANGLE`, `SERIAL_*`) | Key meanings, bin angles, serial settings (angles can be tuned without re-flashing) |
| `ui/keyboard.py` | Catches key presses in the browser and clicks the matching button |
| `services/serial_link.py` | Sends angles to the ESP32. Falls back to **simulated** mode if no board is found |
| `app.py` (`scan`, `manual_sort`, `record`) | What happens on each key press |
| `services/classifier.py` | Webcam + AI (no hardware pins) |

## See it move without hardware: Virtual bin
The Smart bin tab has a **Virtual bin**: an animated servo dial that swings to each bin's angle exactly as the
code tells the real servo to. Press **2/3/4** or **▶ Test all bins** to watch it. With the ESP32 connected, the real
servo moves at the same time (the label switches from SIMULATED to LIVE), so it doubles as a servo test.

## Testing order
1. App with no hardware: the sidebar shows "Simulated". Press **▶ Test all bins** and watch the Virtual bin swing to every bin. Press **1** to check the camera and classifier work.
2. Flash the ESP32, plug it in, click **Retry ESP32 connection**: the sidebar shows "ESP32 connected".
3. Press **▶ Test all bins**, then keypad **2/3/4**: the real servo should tilt to each bin angle and come back, matching the Virtual bin.
4. Wave a hand at the IR sensor: the app should scan automatically.
5. Tune `config.BINS` angles to match the real slope and bins.

If keyboard + serial on one cable misbehave: set `USE_UART_FOR_COMMANDS 1` in the sketch, add a second cable to the "UART" port, and set `SERIAL_PORT` in `.env`.

The old keypad-console sketch (`firmware/keypad_hid/`) and shell (`hardware/shell/`) are kept as a backup.
