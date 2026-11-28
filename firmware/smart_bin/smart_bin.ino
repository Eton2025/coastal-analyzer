/*
  SMART BIN firmware: ESP32-S3-DevKitC-1
  [HW] = every line in this file runs on the board.

  What it does:
    INPUT  (board -> laptop, acts as a USB KEYBOARD):
      - 4-key keypad:   key1 '1' = scan item   key2 '2' / key3 '3' / key4 '4' = manual sort (bins 1-3)
      - IR "Avoid" sensor (37-in-1 kit): item detected on the slope -> types '1' (auto scan)
    OUTPUT (laptop -> board, over USB SERIAL):
      - "A30\n"  -> tilt the slope servo to 30 degrees, wait, then return to level
      - "H\n"    -> return to level now
      The board replies "OK 30" / "OK HOME" so the app knows it worked.

  Arduino IDE setup:
    Board:            ESP32S3 Dev Module
    USB Mode:         USB-OTG (TinyUSB)
    USB CDC On Boot:  Enabled              (gives us Serial over the same cable as the keyboard)
    Flash Size:       16MB  /  PSRAM: OPI PSRAM   (per the hackathon ESP32 tips)
    Library:          "ESP32Servo" by Kevin Harrington  (Sketch > Include Library > Manage Libraries)
    Cable:            the port labelled "USB" (native).
    If upload fails:  Tools > Upload Mode > UART0 / Hardware CDC and use the "UART" port to upload,
                      then move the cable back to "USB" to run.

  Wiring:
    Keypad keys  : one leg -> GPIO 4 / 5 / 6 / 7, other leg -> GND   (internal pull-ups, no resistors)
    IR sensor    : VCC -> 3V3, GND -> GND, OUT -> GPIO 8              (OUT goes LOW when an item is close)
    SG90 servo   : brown -> GND, red -> 5V, orange (signal) -> GPIO 18
    Ask a Fabrication Assistant to check the wiring before powering up (FabLab rule).

  Fallback if keyboard + serial together misbehave:
    set USE_UART_FOR_COMMANDS to 1, plug a SECOND cable into the "UART" port,
    and set SERIAL_PORT in the app's .env to that port.
*/
#include "USB.h"                        // [HW] native USB
#include "USBHIDKeyboard.h"             // [HW] act as a keyboard
#include <ESP32Servo.h>                 // [HW] servo control

USBHIDKeyboard Keyboard;                // [HW] the "virtual keyboard"
Servo slope;                            // [HW] the tilting slope

#define USE_UART_FOR_COMMANDS 0                    // [HW] 1 = commands come in on the "UART" port instead
#if USE_UART_FOR_COMMANDS
  #define CMD Serial0                              // [HW] UART port (second cable)
#else
  #define CMD Serial                               // [HW] same native USB cable as the keyboard
#endif

// ---------- pins ----------
const int  NUM_KEYS = 4;                           // [HW] keypad keys
const int  KEY_PINS[NUM_KEYS] = {4, 5, 6, 7};      // [HW] GPIO per key
const char KEY_CHARS[NUM_KEYS] = {'1', '2', '3', '4'};  // [HW] what each key types (matches app config.KEYMAP)
const int  IR_PIN = 8;                             // [HW] IR obstacle sensor output
const int  SERVO_PIN = 18;                         // [HW] servo signal

// ---------- tuning ----------
const int  HOME_ANGLE = 90;                        // [HW] slope level (must match config.HOME_ANGLE)
const unsigned long DROP_MS = 1200;                // [HW] how long to hold the tilt so the item slides off
const unsigned long DEBOUNCE_MS = 30;              // [HW] ignore key contact bounce
const unsigned long IR_COOLDOWN_MS = 3000;         // [HW] don't auto-scan again for 3 s (item still sliding)
const bool USE_IR_SENSOR = true;                   // [HW] set false if the sensor isn't fitted

bool keyDown[NUM_KEYS];                            // [HW] current key states
unsigned long keyChanged[NUM_KEYS];                // [HW] last change time per key
bool irWasBlocked = false;                         // [HW] was an item there last loop?
unsigned long lastIrScan = 0;                      // [HW] time of last auto-scan
String line = "";                                  // [HW] incoming command text

void setup() {
  for (int i = 0; i < NUM_KEYS; i++) {             // [HW] keypad pins
    pinMode(KEY_PINS[i], INPUT_PULLUP);            // [HW] HIGH normally, LOW when pressed
    keyDown[i] = false;
    keyChanged[i] = 0;
  }
  pinMode(IR_PIN, INPUT_PULLUP);                   // [HW] IR sensor output
  slope.setPeriodHertz(50);                        // [HW] standard servo signal (50 Hz)
  slope.attach(SERVO_PIN, 500, 2400);              // [HW] SG90 pulse range (microseconds)
  slope.write(HOME_ANGLE);                         // [HW] start level
  Keyboard.begin();                                // [HW] start keyboard emulation
  USB.begin();                                     // [HW] connect to laptop
  CMD.begin(115200);                               // [HW] start command serial (must match config.SERIAL_BAUD)
}

void tiltTo(int angle) {                           // [HW] tilt, wait for the item to slide, come back
  angle = constrain(angle, 0, 180);                // [HW] servo limits
  slope.write(angle);                              // [HW] move
  CMD.print("OK ");                                // [HW] tell the app it moved
  CMD.println(angle);
  delay(DROP_MS);                                  // [HW] hold while the item slides into the bin
  slope.write(HOME_ANGLE);                         // [HW] back to level for the next item
}

void handleCommand(String cmd) {                   // [HW] act on one line from the laptop
  cmd.trim();
  if (cmd.length() == 0) return;
  if (cmd[0] == 'A') tiltTo(cmd.substring(1).toInt());           // [HW] "A30" -> 30 degrees
  else if (cmd[0] == 'H') { slope.write(HOME_ANGLE); CMD.println("OK HOME"); }  // [HW] level now
  else CMD.println("ERR unknown command");                       // [HW] anything else
}

void loop() {
  unsigned long now = millis();                    // [HW] ms since power-up

  // 1) keypad -> keystrokes
  for (int i = 0; i < NUM_KEYS; i++) {
    bool down = digitalRead(KEY_PINS[i]) == LOW;   // [HW] pressed?
    if (down != keyDown[i] && now - keyChanged[i] > DEBOUNCE_MS) {  // [HW] real change, not bounce
      keyDown[i] = down;
      keyChanged[i] = now;
      if (down) Keyboard.write(KEY_CHARS[i]);      // [HW] type '1'..'4'
    }
  }

  // 2) IR sensor -> auto "scan" (types '1' when an item arrives)
  if (USE_IR_SENSOR) {
    bool blocked = digitalRead(IR_PIN) == LOW;     // [HW] LOW = something in front of the sensor
    if (blocked && !irWasBlocked && now - lastIrScan > IR_COOLDOWN_MS) {  // [HW] new item, not just the old one
      Keyboard.write('1');                         // [HW] same as pressing "scan"
      lastIrScan = now;
    }
    irWasBlocked = blocked;
  }

  // 3) commands from the laptop -> servo
  while (CMD.available()) {                        // [HW] read incoming characters
    char c = CMD.read();
    if (c == '\n') { handleCommand(line); line = ""; }   // [HW] full line received
    else line += c;
  }

  delay(5);                                        // [HW] small pause
}
