"""
Submersible Pressure Sensor
Output : 4-20mA

Configuration:
- MCP3008
- Raspberry Pi
- WITHOUT Logic Level Converter
- Burden resistor = 100 Ohm
- ADC Reference = 3.3V

Voltage produced:

4mA
0.4V

20mA
2.0V

Safe for MCP3008.

Noise: one ADC sample is not trusted. read() takes PRESSURE_SAMPLES samples
spaced PRESSURE_SAMPLE_INTERVAL_SEC apart, drops the lowest and highest
quarter (spikes) and averages the rest. Every field comes from that one value.
"""

import math
import time

from config import settings
from sensors.mcp3008 import get_mcp3008


class PressureWaterSensor:

    def __init__(
        self,
        channel=None,
        burden_ohm=None,
        adc_ref_voltage=None,
        min_ma=None,
        max_ma=None,
        range_m=None,
        samples=None,
        sample_interval_s=None,
    ):

        self.channel = (
            channel
            if channel is not None
            else settings.ADC_CHANNEL_PRESSURE
        )

        self.burden_ohm = (
            burden_ohm
            if burden_ohm is not None
            else settings.PRESSURE_BURDEN_OHM
        )

        self.adc_ref = (
            adc_ref_voltage
            if adc_ref_voltage is not None
            else settings.PRESSURE_ADC_REF_VOLTAGE
        )

        self.min_ma = (
            min_ma
            if min_ma is not None
            else settings.PRESSURE_MIN_MA
        )

        self.max_ma = (
            max_ma
            if max_ma is not None
            else settings.PRESSURE_MAX_MA
        )

        self.range_m = (
            range_m
            if range_m is not None
            else settings.PRESSURE_RANGE_M
        )

        self.samples = settings.PRESSURE_SAMPLES if samples is None else samples
        self.sample_interval_s = (
            settings.PRESSURE_SAMPLE_INTERVAL_SEC if sample_interval_s is None else sample_interval_s
        )

        values = (self.burden_ohm, self.adc_ref, self.min_ma, self.max_ma, self.range_m)
        if not all(math.isfinite(v) and v > 0 for v in values) or self.max_ma <= self.min_ma:
            raise ValueError("Invalid pressure calibration")
        if not isinstance(self.samples, int) or self.samples < 1:
            raise ValueError("Pressure sample count must be a positive integer")
        if not math.isfinite(self.sample_interval_s) or self.sample_interval_s < 0:
            raise ValueError("Pressure sample interval must be finite and nonnegative")
        self.adc = get_mcp3008()

    # ------------------------------------------------------

    def read_raw(self):

        return self.adc.read_raw(self.channel)

    # ------------------------------------------------------

    def read_voltage(self):

        raw = self.read_raw()

        voltage = raw / 1023.0 * self.adc_ref

        return round(voltage, 4)

    # ------------------------------------------------------

    def read_current_ma(self):

        voltage = self.read_voltage()

        current_ma = voltage / self.burden_ohm * 1000.0

        return round(current_ma, 3)

    # ------------------------------------------------------

    def read_depth_m(self):

        current = self.read_current_ma()

        percent = (
            current - self.min_ma
        ) / (
            self.max_ma - self.min_ma
        )

        percent = max(
            0.0,
            min(1.0, percent)
        )

        return round(
            percent * self.range_m,
            3
        )

    # ------------------------------------------------------

    def read_pressure_bar(self):

        depth = self.read_depth_m()

        pressure = depth * 0.0980665

        return round(
            pressure,
            4
        )

    # ------------------------------------------------------

    def read_filtered_raw(self):
        """Trimmed mean of several samples: the middle half, sorted. Returns
        (value, saturated); saturated means at least half the samples hit 1023."""
        samples = []
        for i in range(self.samples):
            if i and self.sample_interval_s:
                time.sleep(self.sample_interval_s)
            samples.append(self.read_raw())
        samples.sort()
        cut = len(samples) // 4
        kept = samples[cut:len(samples) - cut]
        saturated = samples[len(samples) // 2] >= 1023
        return sum(kept) / len(kept), saturated

    def read(self):

        raw, saturated = self.read_filtered_raw()

        # Derive all fields from one filtered value so faults and depth agree.
        voltage = round(raw / 1023.0 * self.adc_ref, 4)
        current = round(voltage / self.burden_ohm * 1000.0, 3)
        fault = current < self.min_ma - 0.2
        out_of_range = fault or current > self.max_ma + 0.5 or saturated
        fraction = max(0.0, min(1.0, (current - self.min_ma) / (self.max_ma - self.min_ma)))
        depth = None if out_of_range else round(fraction * self.range_m, 3)
        pressure = None if depth is None else round(depth * 0.0980665, 4)

        return {

            "adc_raw": round(raw, 1),

            "voltage": voltage,

            "current_ma": current,

            "depth_m": depth,

            "pressure_bar": pressure,

            "fault_open_loop": fault,
            "fault_out_of_range": out_of_range,

        }
