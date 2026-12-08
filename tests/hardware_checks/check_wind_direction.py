"""
CHECK - Wind direction (4-wire UART vane, "*<1-8>#" text lines)

Reads the REAL vane through sensors/wind_direction.py once a second. Turn the
vane by hand: the direction should follow it through N, NE, E, ... NW.

Before running:
  - EFWS_WIND_DIR_PORT in .env points at the vane (default /dev/serial0),
    not at the modem's AT port
  - the serial login console is off (raspi-config) and, on a Pi 4,
    dtoverlay=disable-bt is in /boot/firmware/config.txt (/boot/config.txt on older Pi OS)
  - stop efws first if it is running, or the port is busy:
      sudo systemctl stop efws

Usage: python3 tests/hardware_checks/check_wind_direction.py
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config import settings
from sensors.wind_direction import WindDirectionSensor


def main():
    print(f"Reading the wind vane on {settings.WIND_DIR_PORT} at {settings.WIND_DIR_BAUDRATE} baud.")
    print("Turn the vane by hand. Ctrl+C to stop.\n")
    sensor = WindDirectionSensor()
    try:
        while True:
            data = sensor.read()
            if data.get("error"):
                print(f"Error: {data['error']}")
            else:
                print(f"Code: {data['direction_code']} | {data['direction_abbr']} | {data['direction_name']}")
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        sensor.close()


if __name__ == "__main__":
    main()
