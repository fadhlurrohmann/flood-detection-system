# EFWS HAT PCB v1.1: design reference

Raspberry Pi 4 HAT, 2 layers, 65 × 56 mm, all parts through-hole. The KiCad 10 project
(`efws_hat`) is kept outside this repository. Wiring instructions: [Pinout.md](Pinout.md).
Power: [PowerSystem.md](PowerSystem.md).

The PCB runs only on the Pi's 5V and 3.3V. There is no 12V or 15V on the board and there
are no protection parts.

## Changes from v1.0

- LLC sockets swapped: J12 (LV) is now on the left, J5 (HV) on the right.
- Added J13 (AQI), J14 (wind speed) and J15 (USB-RS485 adapter).

## Connectors (pin 1 first)

| Ref | Use | Pins |
|---|---|---|
| J1 | Pi 40-pin socket, underside | see [Pinout.md](Pinout.md) |
| J2 | Battery sensor module | S (CH3), GND |
| J3 | Relay module | 5V, GND, IN (GPIO27) |
| J4 | Pressure loop, screw terminal | RET (CH0), 15V− (GND) |
| J5 | LLC HV side, right | HV1 YF SIG, HV2 JSN ECHO, HV 5V, GND, HV3 nc, HV4 nc |
| J12 | LLC LV side, left | LV1 GPIO16, LV2 GPIO18, LV 3V3, GND, LV3 nc, LV4 nc |
| J6 | BME280 | 3V3, GND, SCL, SDA |
| J7 | Rain SEN0575 | 3V3, GND, SCL, SDA |
| J8 | Wind direction | 3V3, GND, sensor TX (GPIO15), sensor RX (GPIO14) |
| J9 | JSN-SR04T | 5V, TRIG (GPIO22), ECHO (to LLC HV2), GND |
| J10 | YF-S201 | 5V, GND, SIG (to LLC HV1) |
| J13 | AQI SEN0460 | 3V3, GND, SCL, SDA |
| J14 | Anemometer | RS485 A, RS485 B, GND |
| J15 | USB-RS485 adapter | RS485 A, RS485 B, GND |

J14 A/B connect only to J15 A/B, not to the Pi.

## Other parts

| Ref | Value | Use |
|---|---|---|
| U1 | MCP3008 in a DIP-16 socket | ADC on SPI0 CE0 |
| C1 | 100nF | U1 decoupling |
| R1 | 100Ω 0.1% | Pressure loop burden, CH0 to GND |
| C4 | 100nF | CH0 filter |

CH3 has no filter capacitor. If the battery reading is noisy or low, lower
`EFWS_SPI_SPEED` or solder 100nF between J2 S and GND.

## Design rules

| Net class | Track | Clearance | Via / drill |
|---|---|---|---|
| Default | 0.3 mm | 0.2 mm | 0.9 / 0.6 mm |
| Power (`+5V`, `+3V3`, `GND`) | 0.8 mm | 0.2 mm | 1.0 / 0.7 mm |

Ground pour on both layers. Copper to board edge: 0.5 mm.

## Before ordering

- [ ] Measure the real LLC module: 6 pins per side, 2.54 mm pitch, rows **10.16 mm** apart,
      pin order as in the table above, LV on the left when the parts face up
- [ ] Measure the screw terminal
- [ ] Run DRC with schematic parity: 0 errors, 0 unconnected. One warning is expected:
      J1 differs from the library footprint
