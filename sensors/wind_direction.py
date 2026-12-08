try:
    import serial
except ImportError:
    serial = None

from config import settings



class WindDirectionSensor:
    """
    4-wire wind-direction vane on UART:
      VCC (merah) -> 3.3V
      GND (hitam) -> GND
      Sensor TX -> GPIO15 / pin 10 (Raspberry Pi RXD)
      Sensor RX -> GPIO14 / pin 8  (Raspberry Pi TXD)

    Protocol: text lines "*<code>#", code 1-8 = N/NE/E/SE/S/SW/W/NW.

    IMPORTANT (Raspberry Pi 4 + UART on GPIO14/15):
    By default /dev/serial0 on a Pi 4 is the mini-UART, whose clock follows
    the VPU core frequency, so the baud rate drifts unless it is locked
    (core_freq=250 in config.txt), and Bluetooth may still own the full UART
    (the Pi 4 default). Empty or random readings from this sensor are the
    typical symptom. Make sure config.txt has dtoverlay=disable-bt (moves the
    PL011 full UART to GPIO14/15) and the serial login console is disabled in
    raspi-config. Otherwise the sensor can return garbage or drop out even
    when the wiring and code are correct.
    """

    def __init__(self):
        if serial is None:
            raise RuntimeError("pyserial is required for the wind-direction sensor")
        self.ser = serial.Serial(
            settings.WIND_DIR_PORT,
            settings.WIND_DIR_BAUDRATE,
            timeout=settings.WIND_DIR_TIMEOUT,
        )
        # Drop stale data that may be sitting in the OS buffer.
        self.ser.reset_input_buffer()
        # Cache of the LAST valid reading -- used when no new line has arrived
        # during this sampling cycle (the sensor sends continuously every
        # beberapa ratus ms, jauh lebih cepat dari siklus baca kita).
        self._last = None

    _COMPASS = {
        1: ("N",  "North"),
        2: ("NE", "Northeast"),
        3: ("E",  "East"),
        4: ("SE", "Southeast"),
        5: ("S",  "South"),
        6: ("SW", "Southwest"),
        7: ("W",  "West"),
        8: ("NW", "Northwest"),
    }

    def _decode(self, code: int):
        abbr, name = self._COMPASS.get(code, (None, None))
        name = name if abbr else f"Unknown ({code})"
        return abbr, name

    def read(self) -> dict:
        """
        Read the latest wind direction from the UART.

        If the buffer is empty when called, wait up to WIND_DIR_TIMEOUT
        for at least one line.

        The last valid reading is returned again when a later cycle
        receives no new data.
        """
        try:
            latest_code = None

            # ---------------------------------------------------------
            # 1. Buffer empty: wait for the first line
            # ---------------------------------------------------------
            if self.ser.in_waiting == 0:
                raw = self.ser.readline().decode(
                    "utf-8",
                    errors="ignore"
                ).strip()

                if raw.startswith("*") and raw.endswith("#"):
                    digits = raw[1:-1]

                    if digits.isdigit():
                        latest_code = int(digits)

            # ---------------------------------------------------------
            # 2. Drain everything left in the buffer
            #    so we keep the NEWEST reading
            # ---------------------------------------------------------
            for _ in range(64):
                if self.ser.in_waiting == 0:
                    break
                raw = self.ser.readline().decode(
                    "utf-8",
                    errors="ignore"
                ).strip()

                if raw.startswith("*") and raw.endswith("#"):
                    digits = raw[1:-1]

                    if digits.isdigit():
                        latest_code = int(digits)

            # ---------------------------------------------------------
            # 3. Got a valid code: update the cache
            # ---------------------------------------------------------
            if latest_code is not None:
                abbr, name = self._decode(latest_code)

                self._last = {
                    "direction_code": latest_code,
                    "direction_abbr": abbr,
                    "direction_name": name,
                }

            # ---------------------------------------------------------
            # 4. Have a cached reading: return it
            # ---------------------------------------------------------
            if self._last is not None:
                return dict(self._last)

            # ---------------------------------------------------------
            # 5. No data has ever arrived
            # ---------------------------------------------------------
            return {
                "direction_code": None,
                "direction_abbr": None,
                "direction_name": None,
                "error": "no data received from the sensor since EFWS started",
            }

        except Exception as e:
            return {
                "direction_code": None,
                "direction_abbr": None,
                "direction_name": None,
                "error": str(e),
            }

    def close(self):
        self.ser.close()
