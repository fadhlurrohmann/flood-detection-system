# EFWS HAT PCB — KiCad Design Reference

Board: Raspberry Pi 4 Model B HAT, 2 layers, 65 × 56.5 mm, 1.6 mm FR4, 1 oz copper.
Start from KiCad's built-in Raspberry Pi HAT project template (outline, M2.5 holes
and 40-pin socket already placed correctly). Wiring rationale: `docs/Pinout.md`;
power: `docs/PowerSystem.md`.

All parts are through-hole (THT) for hand soldering. Sensor/relay connectors are
2.54 mm male pin headers (Dupont wires); J2/J4 are 5.08 mm screw terminals.

The relay is the existing **5V relay module**, plugged into a 3-pin connector (J3).
The siren is wired to the module's COM/NO and the battery directly, so siren current
never flows through this PCB.

**No 12V/15V power on the board, no protection parts.** The PCB runs only on the Pi's
5V/3.3V. J2 (battery sense) and J4 (4-20mA loop return) are measurement connections —
see `docs/PowerSystem.md`.

---

## 1. Net list (what connects to what)

### Power nets
| Net | Connected pins |
|-----|----------------|
| `GND` | J1 pins 6,9,14,20,25,30,34,39 · J2-2 (battery−) · J4-2 (15V supply −) · U1-9, U1-14 · all C− · R1 bottom · R4 bottom · R10/R12 bottoms · LED2 K · J3-2 · sensor connector GNDs |
| `+3V3` | J1 pins 1,17 · U1-16, U1-15 · C1, C2, C3 · J6-1, J7-1, J8-1 |
| `+5V` | J1 pins 2,4 · J3-1 · R13 (DNP) · J9-1, J10-1 |

### Signal nets
| Net | From | To |
|-----|------|----|
| `SPI_MOSI` | J1-19 (GPIO10) | U1-11 DIN |
| `SPI_MISO` | J1-21 (GPIO9) | U1-12 DOUT |
| `SPI_SCLK` | J1-23 (GPIO11) | U1-13 CLK |
| `SPI_CE0` | J1-24 (GPIO8) | U1-10 CS |
| `I2C_SDA` | J1-3 (GPIO2) | J6-4, J7-4 |
| `I2C_SCL` | J1-5 (GPIO3) | J6-3, J7-3 |
| `UART_TX` | J1-8 (GPIO14) | J8-4 (to sensor **RX**) |
| `UART_RX` | J1-10 (GPIO15) | J8-3 (from sensor **TX**) |
| `JSN_TRIG` | J1-15 (GPIO22) | J9-2 |
| `JSN_ECHO_5V` | J9-3 | R9 top |
| `JSN_ECHO` | R9/R10 junction | J1-12 (GPIO18) |
| `YF_SIG_5V` | J10-3 | R11 top, R13 (DNP) |
| `YF_SIG` | R11/R12 junction | J1-36 (GPIO16) |
| `RELAY_IN` | J1-13 (GPIO27) | J3-3 (relay module IN) |
| `LED_STATUS` | J1-16 (GPIO23) | R8 → LED2 A |
| `ADC_CH0` | J4-1 (sensor return) | R1 top, C4, U1-1 |
| `VBAT_SENSE` | J2-1 (battery+) | R3 top |
| `ADC_CH3` | R3/R4 junction | U1-4, C5 |
| spare | U1-2,3,5,6,7,8 (CH1,2,4-7) | J11-1..6 (J11-7 = GND), or "no connect" |

J1 pins 27/28 (ID_SD/ID_SC) and all unused GPIO: **no-connect flag (Q)**.

---

## 2. BOM with KiCad symbol and footprint

| Ref | Value | Symbol | Footprint |
|-----|-------|--------|-----------|
| J1 | Pi 40-pin socket | `Connector:Raspberry_Pi_2_3` (same pinout as Pi 4) | `Connector_PinSocket_2.54mm:PinSocket_2x20_P2.54mm_Vertical` (from template) |
| H1-H4 | M2.5 hole | `Mechanical:MountingHole` | `MountingHole:MountingHole_2.7mm_M2.5` (from template) |
| U1 | MCP3008 | `Analog_ADC:MCP3008` | `Package_DIP:DIP-16_W7.62mm_Socket` |
| C1, C3, C4, C5 | 100nF (C1/C3 decoupling, C4/C5 ADC filter) | `Device:C` | `Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm` |
| C2 | 10µF 16V | `Device:C_Polarized` | `Capacitor_THT:CP_Radial_D5.0mm_P2.00mm` |
| R1 | **100Ω 0.1%** (burden) | `Device:R` | `Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal` |
| R3 | 30kΩ 1% | `Device:R` | same as R1 (all resistors) |
| R4 | 7.5kΩ 1% | `Device:R` | 〃 |
| R8 | 330Ω (status LED) | `Device:R` | 〃 |
| R9, R11 | 10kΩ (divider top) | `Device:R` | 〃 |
| R10, R12 | 20kΩ (divider bottom) | `Device:R` | 〃 |
| R13 | 10kΩ **DNP** (YF pull-up) | `Device:R` | 〃 |
| LED2 | green, status | `Device:LED` | `LED_THT:LED_D3.0mm` |
| J2 | BATT SENSE (BAT+, BAT−) | `Connector:Screw_Terminal_01x02` | `TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal` |
| J4 | LOOP (sensor return, 15V−) | 〃 | 〃 |
| J3 | RELAY module (5V, GND, IN) | `Connector_Generic:Conn_01x03` | `Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical` |
| J6 | BME280 (3V3, GND, SCL, SDA) | `Connector_Generic:Conn_01x04` | `Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical` |
| J7 | RAIN SEN0575 (3V3, GND, SCL, SDA) | 〃 | 〃 |
| J8 | WIND DIR (3V3, GND, RX←sensorTX, TX→sensorRX) | 〃 | 〃 |
| J9 | JSN-SR04T (5V, TRIG, ECHO, GND) | 〃 | 〃 |
| J10 | YF-S201 (5V, GND, SIG) | `Connector_Generic:Conn_01x03` | `Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical` |
| J11 | spare ADC (optional) | `Connector_Generic:Conn_01x07` | `Connector_PinHeader_2.54mm:PinHeader_1x07_P2.54mm_Vertical` |

Notes:
- J2 and J4 look identical: label them clearly (`BAT+ BAT−`, `RETURN 15V−`) — J4-1
  must get the sensor **return** wire, never 15V directly.
- Measure real parts (terminals) with calipers before trusting a footprint.
- Fit R13 only if the YF-S201 SIG line never goes high.

---

## 3. Board Setup values

Design Rules → Constraints (fine for JLCPCB/PCBWay standard):
min track 0.2 mm · min clearance 0.2 mm · via 0.6 mm / drill 0.3 mm · copper-to-edge 0.5 mm.

Net Classes:

| Class | Nets (pattern) | Track | Clearance |
|-------|---------------|-------|-----------|
| Default | everything else | 0.3 mm | 0.2 mm |
| PWR | `+5V`, `+3V3` | 0.8 mm | 0.2 mm |
| SENSE | `VBAT_SENSE` | 0.3 mm | 0.5 mm (battery voltage) |
| GND | `GND` | 1.0 mm (mostly pour) | 0.2 mm |

No high current on this board (largest is the relay module, ~90mA), so 0.8 mm power traces are plenty.

---

## 4. Placement plan (top view, 40-pin socket along the top edge, pin 1 on the left)

Sensor connectors are vertical 2.54 mm male pin headers (Dupont wires plug in from above),
so they don't have to sit on the very edge. 9 connectors (~92 mm incl. gaps) do **not**
fit along one 65 mm edge — use the bottom and left edges, plus a second row inside.

```
 ┌───────────────────────────────────────────────────────────────┐
 │ ○H1      [========== J1 40-pin socket ===========]        ○H2 │
 │ [J6 BME]                                                      │ ← right edge sits next to
 │ [J7 RAIN]   ANALOG CORNER          DIGITAL                    │   the Pi's USB/Ethernet:
 │ [J8 WIND]   U1 MCP3008 (+C1-C3     R8 LED2                    │   no connectors here
 │             hugging pins 15/16)    R9-R12 dividers            │
 │             R1, C4, R3, R4, C5     next to J9/J10             │
 │                                    [J9 JSN] [J10 YF] [J3 RLY] │
 │ ○H3 [J4 LOOP screw] [J2 BATT screw] [J11 spare]           ○H4 │
 └───────────────────────────────────────────────────────────────┘
```

- Keep the analog corner (U1, R1, R3, R4, C4, C5) close to J2/J4, traces short.
- Leave ≥ 3 mm around each pin header so Dupont housings (2.5 mm wide each) fit side by side.
- Screw terminals J2/J4 go on the bottom edge with the wire openings facing out.
- Keep everything on the top side; the space under the HAT is ~10 mm above the Pi.
- Silkscreen every connector pin: `BAT+ BAT−`, `RETURN 15V−`, `5V GND IN`,
  `3V3 GND SCL SDA`, `5V TRIG ECHO GND`, `5V GND SIG`, plus board name / version / date.

## 5. Routing order

1. Power: 5V, 3V3 (0.8 mm).
2. ADC_CH0 / ADC_CH3 — short.
3. SPI, I2C, UART, GPIO (0.3 mm).
4. GND pour on **both** layers, stitching vias every ~10 mm, more around U1.
5. DRC: 0 errors, schematic parity on.
