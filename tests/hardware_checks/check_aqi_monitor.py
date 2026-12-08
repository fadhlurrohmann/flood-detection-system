"""
CHECK - Air quality live monitor: real SEN0460 readings with the rolling ISPU
average (sensors/aqi.py). Runs until Ctrl+C.

For a quick PASS/FAIL check use check_aqi.py instead.

Usage (on the Pi):
  python3 tests/hardware_checks/check_aqi_monitor.py                  # real 24 h window
  python3 tests/hardware_checks/check_aqi_monitor.py --window 120     # 2-minute window, to watch it react
  python3 tests/hardware_checks/check_aqi_monitor.py --wake           # also send the sensor's "wake" command first
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from sensors import aqi


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--addr", default="0x19")
    p.add_argument("--interval", type=float, default=2.0, help="seconds between readings")
    p.add_argument("--window", type=float, default=24 * 3600, help="averaging window in seconds")
    p.add_argument("--warmup", type=float, default=30.0)
    p.add_argument("--wake", action="store_true", help="send the sensor's wake command first")
    args = p.parse_args()
    address = int(args.addr, 0)

    if aqi.SMBus is None:
        print("smbus2 is not installed - pip install smbus2 (and run this on the Raspberry Pi)")
        sys.exit(1)

    try:
        bus = aqi.SMBus(aqi.BUS)
        version = aqi.read_reg(bus, address, aqi.REG_VERSION, 1)[0]
    except Exception as e:
        print(f"No answer at 0x{address:02X}: {type(e).__name__}: {e}")
        sys.exit(1)
    print(f"Sensor found at 0x{address:02X}, firmware {version}")
    print(f"Averaging window: {args.window / 3600:.2f} h   (use --window 120 to watch it react)")

    if args.wake:
        bus.write_i2c_block_data(address, aqi.REG_POWER, [0x02])
        print("Wake command sent.")

    if args.warmup > 0:
        print(f"Warming up {args.warmup:.0f}s (Ctrl+C to skip)...")
        try:
            time.sleep(args.warmup)
        except KeyboardInterrupt:
            pass

    avg25, avg10 = aqi.WindowMean(args.window), aqi.WindowMean(args.window)
    skipped = 0
    print("\ntime      PM1  PM2.5  PM10 | avg2.5  avg10 | ISPU  category            critical  window")
    try:
        while True:
            try:
                pm = aqi.read_pm(bus, address)
            except (OSError, ValueError) as e:
                skipped += 1
                print(f"{time.strftime('%H:%M:%S')}  skipped sample #{skipped}: {e}")
                time.sleep(args.interval)
                continue

            avg25.add(pm["pm25"])
            avg10.add(pm["pm10"])
            a25, a10 = avg25.mean(), avg10.mean()
            value, cat, critical = aqi.ispu(a25, a10)
            cov = avg25.coverage()
            tag = "provisional" if cov < 1.0 else "full"
            print(f"{time.strftime('%H:%M:%S')}  {pm['pm1']:3d}  {pm['pm25']:5d}  {pm['pm10']:4d} |"
                  f" {a25:6.1f} {a10:6.1f} | {value:4d}  {cat:<19} {critical:<8}  {cov*100:3.0f}% {tag}")
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        bus.close()


if __name__ == "__main__":
    main()


if __name__ == "__main__":
    main()
