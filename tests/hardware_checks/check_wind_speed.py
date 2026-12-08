"""
CHECK - Wind speed (ZHAFIRA Hall pulse anemometer on GPIO6 via LLC channel 3)

Reads the REAL anemometer through sensors/wind_speed.py and prints the pulse
count and wind speed every few seconds. tests/test_wind_speed.py checks the
maths with a fake device; this script checks the wiring and the sensor itself.

Named check_ (not test_) so pytest/unittest discovery never imports it: it
opens a GPIO pin, which fails on a machine without the hardware. Run manually
on the Pi. Stop efws first if it is running, or GPIO6 is busy:
  sudo systemctl stop efws

What to look for:
  cups still              -> pulse_count stays 0 (otherwise: noise or no pull-up)
  one slow turn by hand   -> pulse_count = pulses per revolution
                             (set EFWS_ANEM_PULSES_PER_REV in .env)
  spin faster             -> pulse_hz and speed_ms rise
                             (stays 0: check 5V/GND/SIG, J14, LLC HV3->LV3, GPIO6)

Usage:
  python3 tests/hardware_checks/check_wind_speed.py
  python3 tests/hardware_checks/check_wind_speed.py --interval 5
  python3 tests/hardware_checks/check_wind_speed.py --pin 6
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from sensors.wind_speed import WindSpeedSensor


def main():
    parser = argparse.ArgumentParser(description="Live check of the pulse anemometer.")
    parser.add_argument("--interval", type=float, default=2.0,
                        help="seconds to count pulses for each line (default 2)")
    parser.add_argument("--pin", type=int, default=None,
                        help="BCM GPIO pin (default EFWS_GPIO_WIND_SPEED, normally 6)")
    args = parser.parse_args()

    sensor = WindSpeedSensor(pin=args.pin)
    print(f"Counting on GPIO{sensor.pin}, {sensor.ms_per_hz:.3f} m/s per Hz, "
          f"every {args.interval:g} s. Turn the cups by hand. Ctrl+C to stop.")
    total = 0
    try:
        while True:
            result = sensor.read_wind_speed(args.interval)
            total += result["pulse_count"]
            print(f"pulses {result['pulse_count']:4d} (total {total:5d})   "
                  f"{result['pulse_hz']:7.3f} Hz   {result['speed_ms']:7.3f} m/s")
    except KeyboardInterrupt:
        print(f"\nStopped. {total} pulses in total.")
    finally:
        sensor.close()


if __name__ == "__main__":
    main()
