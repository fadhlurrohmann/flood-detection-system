"""Hall-effect pulse anemometer (ZHAFIRA, 3 wires: 5V, GND, SIG).

A magnet on the cup shaft passes a Hall sensor (A3144) and pulls SIG low once
per magnet per revolution. SIG is a 5V signal, so it reaches the Pi through the
LLC (HV3 -> LV3) on GPIO6 (EFWS HAT v1.1, J14).

    revolutions/s = pulses/s / EFWS_ANEM_PULSES_PER_REV
    wind m/s      = 2 * pi * EFWS_ANEM_RADIUS_M * revolutions/s * EFWS_ANEM_CAL_FACTOR

The seller publishes no calibration. Measure the radius (shaft centre to cup
centre), count the pulses in one slow turn, and adjust the factor against a
reference anemometer. The seller states a usable range of 1.5-30 m/s.
"""
import math
import threading
import time

from config import settings

try:
    from gpiozero import DigitalInputDevice
    from gpiozero.pins.lgpio import LGPIOFactory
except ImportError:
    DigitalInputDevice = None
    LGPIOFactory = None


def speed_per_hz(radius_m, pulses_per_rev, cal_factor):
    """Wind speed in m/s produced by one pulse per second."""
    for name, value in (("radius_m", radius_m), ("pulses_per_rev", pulses_per_rev),
                        ("cal_factor", cal_factor)):
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be finite and positive")
    return 2 * math.pi * radius_m * cal_factor / pulses_per_rev


class WindSpeedSensor:
    def __init__(self, pin=None, radius_m=None, pulses_per_rev=None, cal_factor=None, device=None):
        self.pin = settings.GPIO_WIND_SPEED if pin is None else pin
        self.ms_per_hz = speed_per_hz(
            settings.ANEMOMETER_RADIUS_M if radius_m is None else radius_m,
            settings.ANEMOMETER_PULSES_PER_REV if pulses_per_rev is None else pulses_per_rev,
            settings.ANEMOMETER_CAL_FACTOR if cal_factor is None else cal_factor,
        )
        self._lock = threading.Lock()
        self._total_pulses = 0
        self._last_pulses = 0
        self._last_read = time.monotonic()
        self._factory = None
        if device is None:
            if DigitalInputDevice is None:
                raise RuntimeError("Please install gpiozero and lgpio")
            # The sensor only pulls SIG low; the LLC and the Pi pull it up.
            options = {"pin": self.pin, "pull_up": True}
            if LGPIOFactory is not None:
                self._factory = LGPIOFactory()
                options["pin_factory"] = self._factory
            try:
                device = DigitalInputDevice(**options)
            except Exception:
                if self._factory is not None:
                    self._factory.close()
                raise
        self.device = device
        self.device.when_activated = self._count_pulse

    def _count_pulse(self):
        with self._lock:
            self._total_pulses += 1

    def read(self):
        """Nonblocking average since the previous read (first: since startup)."""
        with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_read
            if elapsed <= 0:
                raise RuntimeError("Wind sampling interval must be positive")
            pulses = self._total_pulses - self._last_pulses
            self._last_pulses = self._total_pulses
            self._last_read = now
        hz = pulses / elapsed
        return {
            "speed_ms": round(hz * self.ms_per_hz, 3),
            "pulse_hz": round(hz, 3),
            "pulse_count": pulses,
            "sample_duration_sec": round(elapsed, 3),
        }

    def read_wind_speed(self, duration=5.0):
        """Hardware-check helper: count for `duration` seconds, then read."""
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError("duration must be finite and positive")
        self.read()
        time.sleep(duration)
        return self.read()

    def close(self):
        self.device.close()
        if self._factory is not None:
            self._factory.close()


if __name__ == "__main__":
    sensor = WindSpeedSensor()
    print(f"Counting on GPIO{sensor.pin}, {sensor.ms_per_hz:.3f} m/s per Hz. Ctrl+C to stop.")
    try:
        while True:
            print(sensor.read_wind_speed(2.0))
    except KeyboardInterrupt:
        pass
    finally:
        sensor.close()
