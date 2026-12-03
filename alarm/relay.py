"""
Relay driver - the relay connects the 12V 120dB siren (with built-in LED
flasher) to the 12V battery rail.

Wiring: 5V relay module, GPIO27 -> IN, 5V -> VCC, GND -> GND.
Most such modules are ACTIVE-LOW (IN LOW = relay closed = siren on), which is
the default. If your module is active-HIGH, set EFWS_RELAY_ACTIVE_LOW=false
in .env (see docs/Pinout.md).
"""
from config import settings

try:
    import RPi.GPIO as GPIO
except ImportError:
    GPIO = None


class Relay:
    def __init__(self, pin=None, active_low=None):
        self.pin = pin if pin is not None else settings.GPIO_RELAY_SIREN
        self.active_low = (
            active_low if active_low is not None else settings.GPIO_RELAY_ACTIVE_LOW
        )
        if GPIO is None:
            raise RuntimeError("RPi.GPIO is not available - run this on a Raspberry Pi")
        GPIO.setmode(GPIO.BCM)
        # Start in the OFF state immediately so the siren never blips on init.
        GPIO.setup(self.pin, GPIO.OUT, initial=GPIO.HIGH if self.active_low else GPIO.LOW)

    def on(self):
        GPIO.output(self.pin, GPIO.LOW if self.active_low else GPIO.HIGH)

    def off(self):
        GPIO.output(self.pin, GPIO.HIGH if self.active_low else GPIO.LOW)

    def is_on(self) -> bool:
        state = GPIO.input(self.pin)
        return (state == GPIO.LOW) if self.active_low else (state == GPIO.HIGH)

    def close(self):
        self.off()
        GPIO.cleanup(self.pin)
