"""Laptop -> ESP32 link over USB serial: tells the servo which angle to tilt to.
[HW] This whole file talks to the hardware.

If no ESP32 is plugged in, it runs in SIMULATED mode: nothing breaks, the app just
shows what it would have sent. Handy for testing the camera + AI without hardware.
"""
from typing import Optional

import config


class BinLink:
    def __init__(self):
        self.ser = None                          # [HW] the open serial port (None = simulated)
        self.port = None                         # [HW] which port we connected to
        self.error = ""                          # why we couldn't connect (shown in the UI)
        self.connect()

    @staticmethod
    def find_port() -> Optional[str]:
        """[HW] Use SERIAL_PORT from .env, or guess the ESP32 (macOS: /dev/cu.usbmodem*)."""
        if config.SERIAL_PORT:
            return config.SERIAL_PORT
        try:
            from serial.tools import list_ports  # pyserial
        except ImportError:
            return None
        for p in list_ports.comports():          # [HW] every serial device plugged in
            name = (p.device or "").lower()
            desc = f"{p.description} {p.manufacturer}".lower()
            if "usbmodem" in name or "usbserial" in name or "esp" in desc or "espressif" in desc:
                return p.device
        return None

    def connect(self) -> bool:
        try:
            import serial                        # pyserial
        except ImportError:
            self.error = "pyserial not installed (pip install pyserial)"
            return False
        port = self.find_port()
        if not port:
            self.error = "ESP32 not found. Plugged into the 'USB' port?"
            return False
        try:
            self.ser = serial.Serial(port, config.SERIAL_BAUD, timeout=2)  # [HW] open the port
            self.port, self.error = port, ""
            return True
        except Exception as e:
            self.ser, self.error = None, f"Could not open {port}: {e}"
            return False

    @property
    def simulated(self) -> bool:
        return self.ser is None

    def tilt(self, angle: int) -> str:
        """[HW] Send 'A<angle>' and return the board's reply (or a simulated one)."""
        if self.simulated:
            return f"SIMULATED: would tilt to {angle}°"
        try:
            self.ser.reset_input_buffer()                       # [HW] drop old replies
            self.ser.write(f"A{int(angle)}\n".encode())         # [HW] e.g. "A30\n"
            reply = self.ser.readline().decode(errors="ignore").strip()  # [HW] expect "OK 30"
            return reply or "no reply (check USB CDC On Boot: Enabled)"
        except Exception as e:
            self.ser = None                                     # lost the board -> go simulated
            return f"Lost connection: {e}"

    def home(self) -> str:
        """[HW] Level the slope."""
        if self.simulated:
            return "SIMULATED: home"
        self.ser.write(b"H\n")
        return self.ser.readline().decode(errors="ignore").strip()
