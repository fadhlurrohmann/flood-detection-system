# EFWS power system

The PCB is powered only by the Pi header (5V and 3.3V). The 12V battery and the 15V
supply stay off the board. Wiring steps: [Pinout.md](Pinout.md).

```
12V battery (+) --+--> fuse --> relay COM, NO --> siren (+); siren (−) --> battery (−)
                  +--> anemometer VCC (if its datasheet says 12V)
                  +--> battery sensor MODULE input --> module S and − --> PCB J2

15V supply (+) -----> pressure sensor V+; sensor return --> PCB J4 RET (100 ohm to GND)
15V supply (−) -----> PCB J4 15V-

5V USB-C supply ----> Raspberry Pi 4
                        +--> 5V pins 2/4: relay module, JSN-SR04T, YF-S201, LLC HV
                        +--> 3.3V pin 1:  MCP3008, BME280, SEN0575, SEN0460,
                                          wind direction, LLC LV
```

## Rules

1. Never feed 5V into the PCB while the Pi's USB-C is plugged in.
2. **The battery never connects directly to J2.** J2 S goes straight to MCP3008 CH3 and
   there is no divider on the PCB. Only the sensor module's S output belongs there.
3. **J4 RET is the pressure sensor's return, never 15V.** 15V there puts 2.25W into the
   100Ω resistor and destroys the MCP3008.
4. Common ground is required: the module's − on J2 GND, and 15V− on J4 15V-.
5. Anemometer power never goes through J14. J14 carries only A, B and signal ground.

## Current budget (approximate, from the Pi header)

| Rail | Loads | Total |
|---|---|---|
| 5V | relay 70-90mA, JSN-SR04T 30mA, YF-S201 15mA | about 140mA |
| 3.3V | SEN0460 up to 100mA, other sensors and MCP3008 up to about 50mA | up to about 150mA |

A 4G modem on USB can draw peaks of about 2A, while the Pi 4's USB ports share 1.2A. If the
modem resets, or `vcgencmd get_throttled` is not `0x0`, give the modem its own 5V supply.

## Battery settings (.env)

| Variable | LiFePO4 4S (12.8V) | Li-ion 3S |
|---|---|---|
| `EFWS_BATTERY_MAX_V` | 14.4 | 12.6 |
| `EFWS_BATTERY_MIN_V` | 10.0 | 9.0 |
| `EFWS_BATTERY_DIVIDER_RATIO` | 5.0 (calibrate) | 5.0 (calibrate) |
