"""
CHECK - JSN-SR04T ultrasonic distance (trigger/echo on GPIO, sensors/JSN_SR04T.py)

Prints the distance once a second until Ctrl+C. Hold a flat object (a board,
your hand) in front of the probe and move it: the distance should follow.
The probe cannot see closer than about 20-25 cm.

"No echo" means the reading timed out or was out of range: check the TRIG/ECHO
pins in .env (EFWS_JSN_TRIG / EFWS_JSN_ECHO, default GPIO22 / GPIO18), the 5V supply, and that
nothing is closer than the minimum range. Stop efws first if it is running:
  sudo systemctl stop efws

Usage: python3 tests/hardware_checks/check_JSN_SR04T.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from sensors.JSN_SR04T import JSN_SR04T


def main():
    sensor = JSN_SR04T()
    print(f"Ultrasonic on TRIG=GPIO{sensor.trig}, ECHO=GPIO{sensor.echo}. Ctrl+C to stop.\n")
    readings = misses = 0
    try:
        while True:
            distance_m = sensor.read()
            if distance_m is None:
                misses += 1
                print("No echo from the sensor; check the wiring and power supply.")
            else:
                readings += 1
                print(f"Distance reading: {distance_m * 100:.2f} cm  |  {distance_m:.2f} m")
            time.sleep(1)
    except KeyboardInterrupt:
        print(f"\nStopped. {readings} readings, {misses} without an echo.")
    finally:
        sensor.close()


if __name__ == "__main__":
    main()
