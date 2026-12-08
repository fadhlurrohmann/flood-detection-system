"""Standalone hardware test runner for the YF-S201 flow sensor."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from sensors.YF_S201 import YFS201

sensor = YFS201()
print(f"Listening on GPIO {sensor.GPIO_YF}... Ctrl+C to stop.\n")

try:
    while True:
        flow_rate = sensor.read_flow_rate()
        print(
            f"GPIO {sensor.GPIO_YF} | Pulses: {sensor.pulse_count} /s | "
            f"Flow: {flow_rate:.2f} L/min"
        )
except KeyboardInterrupt:
    print("\nStopped.")
finally:
    sensor.close()