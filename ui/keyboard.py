"""Keyboard shortcuts for Streamlit, so the ESP32-S3 keypad (which acts as a
normal USB keyboard) can drive the app.

[HW] This whole file is the bridge between the keypad and the app: it is where
the key presses typed by the ESP32-S3 are caught and turned into button clicks.

How it works: a tiny invisible component injects JavaScript into the page.
When a mapped key is pressed, it clicks the Streamlit button whose label
starts with that key's tag, e.g. "[1] Protected zones" or "[←] Prev zone".
No serial drivers needed.

If this ever stops working after a Streamlit upgrade, the buttons still work
with a mouse — check the browser console for errors.
"""
import json                                         # turn the Python key map into JavaScript
from typing import Optional
from typing import Optional                         # "a value or None" (Python 3.9 friendly)

import streamlit.components.v1 as components        # lets us put custom HTML/JS on the page

import config                                       # [HW] for config.KEYMAP (key -> action)

SYMBOLS = {"ArrowLeft": "←", "ArrowRight": "→", "ArrowUp": "↑", "ArrowDown": "↓"}  # nicer labels for arrow keys


def _tag(action: str) -> Optional[str]:
    """Tag of the FIRST key mapped to this action, e.g. '[1]' or '[←]'."""
    for key, a in config.KEYMAP.items():            # [HW] look through the key map...
        if a == action:                             # [HW] ...for the key that triggers this action
            return f"[{SYMBOLS.get(key, key)}]"     # [HW] e.g. "1" -> "[1]", "ArrowLeft" -> "[←]"
    return None                                     # action has no key


def button_label(action: str, text: str) -> str:
    tag = _tag(action)                              # [HW] find the key for this button
    return f"{tag} {text}" if tag else text         # [HW] "[1] Protected zones" — the JS finds buttons by this tag


def enable_shortcuts() -> None:
    # every key -> the tag of the button it should click
    targets = {key: _tag(action) for key, action in config.KEYMAP.items()}  # [HW] e.g. {"1": "[1]", ...}

    js = f"""
    <script>
    const doc = window.parent.document;             // [HW] the main Streamlit page (we run in a hidden frame)
    doc.__mspTargets = {json.dumps(targets)};       // [HW] key -> button tag, refreshed on every rerun
    if (!doc.__mspKeysBound) {{                      // only attach the listener once
      doc.__mspKeysBound = true;                    // remember that we attached it
      doc.addEventListener("keydown", (e) => {{      // [HW] runs on EVERY key press, incl. the ESP32 keypad
        const tag = (e.target.tagName || "").toLowerCase();               // where the user is typing
        if (["input", "textarea", "select"].includes(tag)) return;        // don't hijack typing in text boxes
        if (e.repeat) return;                                             // [HW] ignore a key being held down
        const prefix = doc.__mspTargets[e.key];     // [HW] which button tag belongs to this key?
        if (!prefix) return;                        // not one of our keys -> do nothing
        const btn = Array.from(doc.querySelectorAll("button"))            // all buttons on the page
          .find((b) => b.innerText.trim().startsWith(prefix));            // [HW] the one labelled "[1] ..." etc.
        if (btn) {{ e.preventDefault(); btn.click(); }}                    // [HW] click it = same as a mouse click
      }});
    }}
    </script>
    """
    components.html(js, height=0)                   # [HW] add the script to the page, invisible (0 px tall)
