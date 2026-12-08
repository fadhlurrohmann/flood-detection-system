"""
TEST - Air quality maths and I2C decoding (sensors/aqi.py), no hardware.

  1. ISPU sub-index / category / overall maths at the breakpoints
  2. the rolling average forgets old values (a spike drops out of the window)
  3. the sensor-read helper decodes big-endian values and rejects/retries
     the glitch where bit 15 is set (e.g. 32769 = 0x8001), using a fake I2C bus

The live check of the real SEN0460 is tests/hardware_checks/check_aqi.py.

Usage: python3 tests/test_aqi.py
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sensors import aqi


class FakeBus:
    """Returns scripted 2-byte values per register; the last one repeats forever."""

    def __init__(self, script):
        self.script = {reg: list(values) for reg, values in script.items()}
        self.reads = 0

    def read_i2c_block_data(self, address, reg, length):
        self.reads += 1
        values = self.script[reg]
        value = values.pop(0) if len(values) > 1 else values[0]
        return [(value >> 8) & 0xFF, value & 0xFF][:length]


class ISPUTests(unittest.TestCase):
    def test_sub_index_breakpoints(self):
        cases = [
            (0, aqi.PM25_KNOTS, 0),          # 0 ug/m3
            (15.5, aqi.PM25_KNOTS, 50),      # top of Baik
            (55.4, aqi.PM25_KNOTS, 100),
            (150.4, aqi.PM25_KNOTS, 200),
            (50, aqi.PM10_KNOTS, 50),
            (150, aqi.PM10_KNOTS, 100),
            (35.45, aqi.PM25_KNOTS, 75),     # midway in a band interpolates linearly
            (600, aqi.PM25_KNOTS, 500),      # beyond the scale is capped
            (None, aqi.PM25_KNOTS, 0),       # missing data is not an alarm
        ]
        for value, knots, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(aqi.sub_index(value, knots), expected)

    def test_category(self):
        for value, expected in [(0, "Baik"), (50, "Baik"), (51, "Sedang"), (100, "Sedang"),
                                (101, "Tidak Sehat"), (200, "Tidak Sehat"),
                                (201, "Sangat Tidak Sehat"), (300, "Sangat Tidak Sehat"),
                                (301, "Berbahaya"), (500, "Berbahaya")]:
            with self.subTest(value=value):
                self.assertTrue(aqi.category(value).startswith(expected), aqi.category(value))

    def test_overall_is_worst_sub_index(self):
        value, cat, critical = aqi.ispu(35.45, 200)
        self.assertEqual(value, 125)
        self.assertTrue(cat.startswith("Tidak Sehat"))
        self.assertEqual(critical, "PM10")

        value, _, critical = aqi.ispu(100, 20)
        self.assertEqual(critical, "PM2.5")
        self.assertEqual(value, aqi.sub_index(100, aqi.PM25_KNOTS))


class WindowMeanTests(unittest.TestCase):
    def test_spike_leaves_the_window(self):
        w = aqi.WindowMean(window_s=100)
        self.assertIsNone(w.mean())
        w.add(1000, now=0)                       # a one-off spike
        for t in range(1, 6):
            w.add(10, now=t)
        self.assertGreater(w.mean(), 100, "the spike should be in the average at first")
        for t in range(6, 111):
            w.add(10, now=t)
        self.assertAlmostEqual(w.mean(), 10, msg="after the window passes, the spike should be gone")

    def test_coverage(self):
        w = aqi.WindowMean(window_s=100)
        self.assertAlmostEqual(w.coverage(now=w.started + 50), 0.5)
        self.assertEqual(w.coverage(now=w.started + 500), 1.0)


class ReadPMTests(unittest.TestCase):
    PM1, PM25, PM10 = aqi.REG_ATM["pm1"], aqi.REG_ATM["pm25"], aqi.REG_ATM["pm10"]

    def test_decodes_big_endian(self):
        bus = FakeBus({self.PM1: [8], self.PM25: [0x012C], self.PM10: [0x0190]})
        self.assertEqual(aqi.read_pm(bus, 0x19), {"pm1": 8, "pm25": 300, "pm10": 400})

    def test_bit15_glitch_is_reread(self):
        # the real glitch: first read has bit 15 set, the re-read is clean
        bus = FakeBus({self.PM1: [0x8000, 0x0000], self.PM25: [0x8001, 0x0001], self.PM10: [0x8001, 0x0002]})
        result = aqi.read_pm(bus, 0x19)
        self.assertEqual(result, {"pm1": 0, "pm25": 1, "pm10": 2})
        self.assertTrue(all(v < 0x8000 for v in result.values()))

    def test_stuck_glitch_raises(self):
        # never clears -> must raise, so the caller can skip the sample
        bus = FakeBus({self.PM1: [0x8000], self.PM25: [0x8001], self.PM10: [0x8002]})
        with self.assertRaises(ValueError):
            aqi.read_pm(bus, 0x19, retries=2)


if __name__ == "__main__":
    unittest.main()
