/*
  ESP32-S3 keypad -> USB keyboard for the Coastal MSP Planner.
  [HW] = EVERY line in this file runs on the ESP32-S3 board itself.

  The board shows up on the laptop as a normal keyboard, so the Streamlit app
  just sees key presses "1" "2" "3" "4". No serial drivers, no Python code.

  Arduino IDE setup (esp32 board package by Espressif):
    Board:     "ESP32S3 Dev Module" (our board: ESP32-S3-DevKitC-1)
    USB Mode:  "USB-OTG (TinyUSB)"
    Plug the cable into the port labelled "USB" (native), NOT "UART"/"COM".
    (To re-flash, you may need to hold BOOT while plugging in.)

  Wiring (USE_TOUCH = false, mechanical keys):
    each key: one leg -> GPIO pin below, other leg -> GND
    (internal pull-ups are used, so no resistors needed)

  Custom conductive pads (USE_TOUCH = true):
    each pad/wire -> one touch-capable GPIO (GPIO1-14 on the S3)
    Pads are calibrated at power-up: DON'T touch them for the first second.

  Key map (must match config.KEYMAP in the app):
    key 1 -> '1' protected zones   key 2 -> '2' shipping lanes
    key 3 -> '3' waste/runoff      key 4 -> '4' AI insights
*/
#include "USB.h"                           // [HW] ESP32-S3 native USB driver
#include "USBHIDKeyboard.h"                // [HW] lets the board pretend to be a USB keyboard

USBHIDKeyboard Keyboard;                   // [HW] the "virtual keyboard" object we send keys through

const bool USE_TOUCH = false;              // [HW] false = mechanical keys, true = conductive touch pads

const int  NUM_KEYS = 4;                   // [HW] how many inputs we read
const int  PINS[NUM_KEYS] = {4, 5, 6, 7};  // [HW] GPIO pin for each key (avoid boot pins GPIO0/3/45/46)
const char KEYS[NUM_KEYS] = {'1', '2', '3', '4'};  // [HW] character typed for each key -> app's KEYMAP

const unsigned long DEBOUNCE_MS = 30;      // [HW] ignore the metal contacts "bouncing" for 30 ms
// Touch: S3 readings go UP when touched. Two thresholds = no flicker
const float TOUCH_ON  = 1.30;              // [HW] counts as pressed when reading > baseline x 1.30
const float TOUCH_OFF = 1.15;              // [HW] counts as released when reading < baseline x 1.15

bool pressed[NUM_KEYS];                    // [HW] current state of each key (true = held down)
unsigned long lastChange[NUM_KEYS];        // [HW] time (ms) each key last changed, for debouncing
uint32_t baseline[NUM_KEYS];               // [HW] untouched reading of each touch pad

void setup() {                             // [HW] runs once when the board powers up
  for (int i = 0; i < NUM_KEYS; i++) {     // [HW] go through every key
    if (!USE_TOUCH) pinMode(PINS[i], INPUT_PULLUP);  // [HW] pin reads HIGH normally, LOW when key connects it to GND
    pressed[i] = false;                    // [HW] start with every key released
    lastChange[i] = 0;                     // [HW] no changes yet
  }
  if (USE_TOUCH) {                         // [HW] only for conductive pads:
    delay(500);                            // [HW] wait for hands to move away / power to settle
    for (int i = 0; i < NUM_KEYS; i++) {   // [HW] for each pad...
      uint32_t sum = 0;                    // [HW] running total of readings
      for (int n = 0; n < 16; n++) { sum += touchRead(PINS[i]); delay(5); }  // [HW] take 16 readings
      baseline[i] = sum / 16;              // [HW] their average = the pad's "untouched" level
    }
  }
  Keyboard.begin();                        // [HW] start the keyboard emulation
  USB.begin();                             // [HW] connect to the laptop over USB as a keyboard
}

bool readKey(int i) {                      // [HW] returns true if key i is pressed right now
  if (!USE_TOUCH) return digitalRead(PINS[i]) == LOW;  // [HW] mechanical: LOW = key pressed
  uint32_t v = touchRead(PINS[i]);         // [HW] touch: read the pad's capacitance
  float limit = pressed[i] ? TOUCH_OFF : TOUCH_ON;     // [HW] hysteresis: harder to press than to release
  return v > baseline[i] * limit;          // [HW] pressed if reading is above the threshold
}

void loop() {                              // [HW] runs forever, about 200 times a second
  unsigned long now = millis();            // [HW] milliseconds since power-up
  for (int i = 0; i < NUM_KEYS; i++) {     // [HW] check every key
    bool down = readKey(i);                // [HW] is it pressed right now?
    if (down != pressed[i] && now - lastChange[i] > DEBOUNCE_MS) {  // [HW] changed, and not just bounce?
      pressed[i] = down;                   // [HW] remember the new state
      lastChange[i] = now;                 // [HW] remember when it changed
      if (down) Keyboard.write(KEYS[i]);   // [HW] on press only: type '1'..'4' on the laptop
    }
  }
  delay(5);                                // [HW] short pause so the loop doesn't hog the CPU
}
