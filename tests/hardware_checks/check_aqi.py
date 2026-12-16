"""
CHECK - Air quality: real SEN0460 particulate sensor on I2C (sensors/aqi.py)

  - the sensor answers on the I2C address, reports its firmware version
  - N readings succeed, values are plausible, and PM1 <= PM2.5 <= PM10
  - how many samples had to be skipped because of the bit-15 glitch

The maths and decoding are checked without hardware by tests/test_aqi.py.
For a continuous view with the 24 h ISPU average use check_aqi_monitor.py.

Before running:
  sudo raspi-config -> Interface Options -> I2C -> Yes
  i2cdetect -y 1     -> 19 must appear
  pip install smbus2

Usage:
  python3 tests/hardware_checks/check_aqi.py
  python3 tests/hardware_checks/check_aqi.py --count 20 --interval 2 --warmup 30
  python3 tests/hardware_checks/check_aqi.py --wake --warmup 30   # send the wake command first

Readings of 0-1 ug/m3 can be genuinely clean air or a fan that is not pulling air.
The 0.3 um particle count tells them apart: clean indoor air still counts hundreds
per 0.1 L. To be sure, hold smoke (a blown-out match or incense) near the inlet:
PM2.5 must jump to tens or hundreds within a few seconds.
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from sensors import aqi


# DFRobot SEN0460 register map: standard (CF=1) PM and particle counts per 0.1 L of air
REG_STD = {"pm1": 0x05, "pm25": 0x07, "pm10": 0x09}
REG_COUNT = {"0.3um": 0x11, "0.5um": 0x13, "1.0um": 0x15, "2.5um": 0x17, "5.0um": 0x19, "10um": 0x1B}

failures = []
checks = 0


def check(condition, label, detail=""):
    """Record one result and print it."""
    global checks
    checks += 1
    if condition:
        print(f"  ✅ {label}")
    else:
        print(f"  ❌ {label}" + (f"  ({detail})" if detail else ""))
        failures.append(label)


def check_live(args):
    if aqi.SMBus is None:
        check(False, "smbus2 is installed", "pip install smbus2, and run this on the Pi")
        return
    address = int(args.addr, 0)
    try:
        bus = aqi.SMBus(aqi.BUS)
        version = aqi.read_reg(bus, address, aqi.REG_VERSION, 1)[0]
    except Exception as e:
        check(False, f"sensor answers at 0x{address:02X}", f"{type(e).__name__}: {e}")
        print("     Check i2cdetect -y 1 (19 must appear), the SDA/SCL wiring and the power.")
        return
    check(True, f"sensor answers at 0x{address:02X}, firmware version {version}")

    if args.wake:
        bus.write_i2c_block_data(address, aqi.REG_POWER, [0x02])
        print("  Sent wake command (fan on)")

    if args.warmup > 0:
        print(f"  Warming up {args.warmup:.0f}s (Ctrl+C to skip)...")
        try:
            time.sleep(args.warmup)
        except KeyboardInterrupt:
            pass

    readings, skipped = [], 0
    print("   PM1  PM2.5  PM10")
    try:
        for _ in range(args.count):
            try:
                pm = aqi.read_pm(bus, address)
            except (OSError, ValueError) as e:
                skipped += 1
                print(f"   skipped: {e}")
            else:
                readings.append(pm)
                print(f"  {pm['pm1']:4d}  {pm['pm25']:5d}  {pm['pm10']:4d}")
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("  Stopped early.")
    finally:
        bus.close()

    check(len(readings) > 0, "at least one valid reading", f"{skipped} skipped")
    if not readings:
        return

    # Diagnostic: standard values and raw particle counts (not PASS/FAIL)
    try:
        bus = aqi.SMBus(aqi.BUS)
        def word(reg):
            hi, lo = aqi.read_reg(bus, address, reg, 2)
            return (hi << 8) | lo
        std = {k: word(r) for k, r in REG_STD.items()}
        counts = {k: word(r) for k, r in REG_COUNT.items()}
        bus.close()
        print(f"  Standard (CF=1): PM1 {std['pm1']}  PM2.5 {std['pm25']}  PM10 {std['pm10']}")
        print("  Particles per 0.1 L: " + "  ".join(f"{k} {v}" for k, v in counts.items()))
        if max(r["pm10"] for r in readings) <= 2:
            if counts["0.3um"] < 50:
                print("  ⚠️  PM ~0 AND almost no particles counted: the fan is probably not pulling air.")
                print("     Listen/feel for the fan; try --wake; try a 5V supply (keep SDA/SCL at 3.3V).")
            else:
                print("  ℹ️  PM ~0 but particles are counted: the sensor works, the air is just clean.")
                print("     Confirm with smoke near the inlet: PM2.5 should jump within seconds.")
    except Exception as e:
        print(f"  (diagnostic read failed: {type(e).__name__}: {e})")
    check(all(0 <= v <= 1000 for r in readings for v in r.values()),
          "all values are within 0-1000 ug/m3 (the sensor's maximum range)")
    bad_order = sum(1 for r in readings if not r["pm1"] <= r["pm25"] <= r["pm10"])
    check(bad_order <= max(1, len(readings) // 5),
          "PM1 <= PM2.5 <= PM10 holds (size bins are cumulative)", f"{bad_order} of {len(readings)} violated")
    check(skipped <= len(readings), "skipped samples (bit-15 glitch) are not the majority",
          f"{skipped} skipped vs {len(readings)} valid")
    last = readings[-1]
    value, cat, critical = aqi.ispu(last["pm25"], last["pm10"])
    print(f"  Last reading -> instantaneous ISPU {value} ({cat}, critical {critical})"
          "  [the real index uses 24 h averages]")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--addr", default="0x19")
    p.add_argument("--count", type=int, default=10)
    p.add_argument("--interval", type=float, default=2.0)
    p.add_argument("--warmup", type=float, default=10.0)
    p.add_argument("--wake", action="store_true", help="send the wake (fan on) command first")
    args = p.parse_args()

    print("=" * 60)
    print("  CHECK - Air quality sensor (SEN0460, live)")
    print("=" * 60)
    try:
        check_live(args)
    except Exception as e:
        check(False, "live check ran without crashing", f"{type(e).__name__}: {e}")

    print("\n" + "=" * 60)
    if failures:
        print(f"  ❌ {len(failures)} of {checks} checks FAILED")
        for f in failures:
            print(f"   - {f}")
        return 1
    print(f"  ✅ All {checks} checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
