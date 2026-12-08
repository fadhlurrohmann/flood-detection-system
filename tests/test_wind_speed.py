import math
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("EFWS_API_URL", "http://127.0.0.1:9")

from sensors import wind_speed
from sensors.wind_speed import WindSpeedSensor, speed_per_hz


class FakeDevice:
    def __init__(self):
        self.when_activated = None
        self.closed = False

    def pulse(self, n):
        for _ in range(n):
            self.when_activated()

    def close(self):
        self.closed = True


class WindSpeedSensorTests(unittest.TestCase):
    def make(self, **kwargs):
        device = FakeDevice()
        options = {"radius_m": 0.07, "pulses_per_rev": 1, "cal_factor": 2.5, "device": device}
        options.update(kwargs)
        return WindSpeedSensor(**options), device

    def test_speed_per_hz_formula(self):
        self.assertAlmostEqual(speed_per_hz(0.07, 1, 2.5), 2 * math.pi * 0.07 * 2.5)
        self.assertAlmostEqual(speed_per_hz(0.07, 2, 2.5), math.pi * 0.07 * 2.5)
        for bad in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                speed_per_hz(bad, 1, 1)

    def test_read_converts_pulse_rate_since_previous_read(self):
        sensor, device = self.make()
        with patch.object(wind_speed.time, "monotonic", side_effect=[100.0, 110.0, 120.0]):
            sensor._last_read = wind_speed.time.monotonic()
            device.pulse(20)
            first = sensor.read()
            second = sensor.read()
        self.assertEqual(first["pulse_count"], 20)
        self.assertEqual(first["pulse_hz"], 2.0)
        self.assertEqual(first["speed_ms"], round(2.0 * speed_per_hz(0.07, 1, 2.5), 3))
        self.assertEqual(second["pulse_count"], 0)
        self.assertEqual(second["speed_ms"], 0.0)

    def test_uses_settings_defaults(self):
        with patch.multiple(wind_speed.settings, GPIO_WIND_SPEED=6, ANEMOMETER_RADIUS_M=0.1,
                            ANEMOMETER_PULSES_PER_REV=2, ANEMOMETER_CAL_FACTOR=3.0):
            sensor = WindSpeedSensor(device=FakeDevice())
        self.assertEqual(sensor.pin, 6)
        self.assertAlmostEqual(sensor.ms_per_hz, speed_per_hz(0.1, 2, 3.0))

    def test_close_releases_device(self):
        sensor, device = self.make()
        sensor.close()
        self.assertTrue(device.closed)


if __name__ == "__main__":
    unittest.main()
