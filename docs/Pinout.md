# EFWS — Output & Wiring Reference

Final hardware (EFWS HAT PCB on a Raspberry Pi 4 Model B):
**Raspberry Pi 4 · EFWS HAT PCB · MCP3008 (SPI ADC 8-ch) · BME280 (I2C)
· DFRobot SEN0575 rainfall (I2C) · Submersible Pressure Sensor (4-20mA loop)
· JSN-SR04T ultrasonic · YF-S201 water flow · UART wind-direction sensor
· RS485 Anemometer (USB) · A7670E OR SIM7600 (USB, auto-detect)
· 5V Relay module · 12V Siren**

More detail: `docs/PCB.md` (PCB), `docs/PowerSystem.md` (power).

> No flame sensor, no separate buzzer — one relay + siren gives 2 alarm levels
> (WARNING = slow pulse, CRITICAL = continuous, see `alarm/siren.py`).
> Thresholds are evaluated locally only to drive the siren; the official alarm
> evaluation happens in the backend.

### Changes from the old prototype docs — do not wire from old versions

| Old docs | Now |
|----------|-----|
| Logic Level Converter on every signal | 10k/20k dividers, only for 5V digital inputs (YF-S201, JSN-SR04T ECHO) |
| Pressure: 250Ω → LLC → CH4 | 100Ω → **CH0** directly |
| Battery: 0-25V module → LLC → CH5 | 30k/7.5k divider (÷5) → **CH3** directly |
| MQ-2, MQ-135, soil probes | Removed |

---

## 1. Raspberry Pi 4 — Pins Used (BCM numbering)

| Function | GPIO (BCM) | Physical Pin | Notes |
|----------|------------|--------------|-------|
| 3.3V rail | — | 1, 17 | MCP3008, BME280, SEN0575, wind direction |
| 5V rail | — | 2, 4 | Relay module, YF-S201, JSN-SR04T |
| GND | — | 6, 9, 14, 20, 25, 30, 34, 39 | All connected |
| I2C SDA | GPIO2 | 3 | BME280 + SEN0575 |
| I2C SCL | GPIO3 | 5 | BME280 + SEN0575 |
| UART TXD → wind sensor RX | GPIO14 | 8 | |
| UART RXD ← wind sensor TX | GPIO15 | 10 | |
| JSN-SR04T ECHO | GPIO18 | 12 | Via divider |
| Siren relay IN | GPIO27 | 13 | Active-LOW (default) |
| JSN-SR04T TRIG | GPIO22 | 15 | |
| Status LED | GPIO23 | 16 | Heartbeat |
| SPI MOSI → MCP3008 DIN | GPIO10 | 19 | |
| SPI MISO ← MCP3008 DOUT | GPIO9 | 21 | |
| SPI SCLK → MCP3008 CLK | GPIO11 | 23 | |
| SPI CE0 → MCP3008 CS | GPIO8 | 24 | |
| YF-S201 pulses | GPIO16 | 36 | Via divider |

All Pi GPIO pins and MCP3008 inputs: **0-3.3V only**.

```bash
sudo raspi-config
# Interface Options → SPI → Yes
# Interface Options → I2C → Yes
# Interface Options → Serial Port → login shell: No, hardware: Yes
# add  dtoverlay=disable-bt  to /boot/firmware/config.txt, then reboot
```

---

## 2. MCP3008 — Wiring to Raspberry Pi

| MCP3008 Pin | Connect To | Notes |
|-------------|------------|-------|
| VDD (16), VREF (15) | 3.3V | **Never 5V**; 100nF decoupling |
| AGND (14), DGND (9) | GND | |
| CLK (13) | GPIO11 | |
| DOUT (12) | GPIO9 | |
| DIN (11) | GPIO10 | |
| CS (10) | GPIO8 | |

| Channel | Signal | Voltage at pin |
|---------|--------|----------------|
| **CH0** | Pressure sensor (100Ω burden) | 0.4-2.0V |
| **CH3** | Battery ÷ 5 | ~2.6V typ, max 2.92V |
| CH1, CH2, CH4-CH7 | Spare | — |

Verify: `ls /dev/spidev*` → `/dev/spidev0.0`

---

## 3. Signal-Level Rules

- **Analog → MCP3008 directly, never through a level shifter.** LLC boards have
  10k pull-ups on every pin that pull an analog voltage toward 5V/3.3V, so the
  reading is wrong. Scale higher voltages with a resistor divider.
- **5V digital inputs → 10k/20k divider** (5V × 20/30 = 3.33V):

```
5V signal ── 10kΩ ──┬── Pi GPIO
                  20kΩ
                    │
                   GND
```

- **Pi outputs** (JSN TRIG, relay IN) are driven at 3.3V directly.

---

## 4. Sensor-by-Sensor Wiring Details

### BME280 (temperature / humidity / pressure) — I2C
| Pin | Connect to |
|-----|-----------|
| VIN | 3.3V |
| GND | GND |
| SCL | GPIO3 (pin 5) |
| SDA | GPIO2 (pin 3) |

Address `0x76` (or `0x77`, set `EFWS_BME280_ADDR`). Mount it in the enclosure
vent, away from the Pi's heat.

### DFRobot SEN0575 Rainfall — I2C
| Pin | Connect to |
|-----|-----------|
| VCC | 3.3V |
| GND | GND |
| SCL | GPIO3 (pin 5) — shared with BME280 |
| SDA | GPIO2 (pin 3) — shared with BME280 |

Address `0x1D` — different from the BME280, so no multiplexer needed.
Check: `i2cdetect -y 1` → shows `1d` and `76`/`77`.

### Submersible Pressure Sensor — 4-20mA loop (water level)
```
 off-board:  15V supply (+) ──► Sensor V+
                                Sensor return ──► PCB J4-1 (LOOP IN)
             15V supply (−) ──► PCB J4-2 (GND)

 on PCB:     J4-1 ──┬──────────── MCP3008 CH0
                    ├── 100nF ── GND
             R_BURDEN 100Ω 0.1%
                    │
                   GND ── J4-2
```

| Point | Connect to |
|-------|------------|
| Sensor V+ | External 15V supply (+), directly — the 15V does **not** enter the PCB |
| Sensor return | PCB J4-1 → top of R_BURDEN (100Ω, 0.1%) → MCP3008 **CH0** |
| 15V supply − | PCB J4-2 (GND) — required, it closes the loop and gives the common ground |

- 4mA × 100Ω = **0.4V** (empty), 20mA × 100Ω = **2.0V** (full).
- `.env`: `EFWS_PRESSURE_BURDEN_OHM=100`, `EFWS_PRESSURE_RANGE_M` = sensor range
  from the datasheet (default 3.0).
- `waterLevelCurrentMa` ≈ 0mA means a **broken cable**, not empty water.

### Battery Voltage — on-board divider
```
Battery+ ── J2-1 ── 30kΩ ──┬── MCP3008 CH3
                                ├── 100nF ── GND
                              7.5kΩ
                                │
                          GND ── J2-2 ── Battery−
```
- J2 is a **measurement** connection only (< 1mA), it does not power the board.
- Ratio 5.0: `V_battery = raw / 1023 × 3.3 × 5`.
- Calibrate: `EFWS_BATTERY_DIVIDER_RATIO = V_battery / V_CH3` (multimeter).
- `EFWS_BATTERY_MAX_V` / `EFWS_BATTERY_MIN_V` default 12.6V / 9.0V.

### YF-S201 (water flow)
| Wire | Connect to |
|------|-----------|
| VCC (red) | 5V |
| GND (black) | GND |
| SIG (yellow) | 10k/20k divider → **GPIO16** (pin 36) |

- Digital pulses — does **not** go to the MCP3008.
- `EFWS_FLOW_PULSES_PER_LITER` default 12.0 (2-inch); calibrate with a known volume.

### JSN-SR04T (ultrasonic distance)
| Pin | Connect to |
|-----|-----------|
| 5V | 5V |
| GND | GND |
| TRIG | **GPIO22** (pin 15), direct |
| ECHO | 10k/20k divider → **GPIO18** (pin 12) |

Module must be in trigger/echo mode (the default mode).

### UART Wind-Direction Sensor
| Wire | Connect to |
|------|-----------|
| VCC (red) | 3.3V |
| GND (black) | GND |
| TX (yellow) | **GPIO15** / RXD (pin 10) |
| RX (green) | **GPIO14** / TXD (pin 8) |

- Protocol `*<1-8>#` (N/NE/E/SE/S/SW/W/NW), 9600 baud, `/dev/serial0`.
- Needs `dtoverlay=disable-bt`, otherwise the Pi 4 mini-UART's baud rate drifts.
  Check: `ls -l /dev/serial0` → `ttyAMA0`.

### RS485 Anemometer (wind speed, Modbus RTU)
| Connection | Connect to |
|-----------|------------|
| A (D+) | USB-RS485 adapter A |
| B (D−) | USB-RS485 adapter B |
| VCC | External 12V (or 5V, per datasheet) — wired directly, not through the PCB |
| GND | Supply − |

USB-RS485 → Pi USB → `/dev/ttyUSB0`. Defaults: 9600 baud, slave ID 1,
register 0, scale 0.1 — check against the datasheet.

### A7670E OR SIM7600 (4G + GNSS) — install only one
| Connection | Details |
|-----------|---------|
| Power | Per module board (5V or 3.7-4.2V Li-ion) |
| Data | USB → Pi, appears as several `/dev/ttyUSBx` |
| LTE + GNSS antennas | Both required |
| SIM card | Insert before power-on |

`communication/sim_detector.py` auto-detects the module. Setup:
`docs/Setup-SIM7600E & SIM7670.md`. Check: `python3 tests/test_sim_detector.py`.

### 5V Relay → 12V Siren
```
Control side (Pi):                 High-power side (12V):
  GPIO27 ──► relay IN                Battery+  ─── relay COM
  5V     ──► relay VCC               relay NO  ─── Siren (+)
  GND    ──► relay GND               Siren (−) ─── Battery−
```
- Default **active-LOW** (IN LOW = siren on), `EFWS_RELAY_ACTIVE_LOW=true`.
  If your module is active-HIGH, set it to `false`.
- COM/NO: siren is off when the relay is not energized.
- ⚠️ The 12V siren line **must never** touch any Pi pin.

---

## 5. Signal Block Diagram

```
Battery ÷5 (≤2.92V) ─────────┐
Pressure via 100Ω (0.4-2.0V) ┤
                             ▼
                  MCP3008 CH0, CH3 (SPI0)
                             │
BME280 + SEN0575 (I2C) ──────┤
Wind direction (UART) ───────┤
JSN-SR04T, YF-S201 (GPIO) ───┤
RS485 Anemometer (USB) ──────┤
A7670E / SIM7600 (USB) ──────┤
                             ▼
                  Raspberry Pi 4 — main.py
                  1) read all sensors
                  2) save to SQLite first
                  3) local evaluation → siren
                  4) send to API — fail? queue it
                  5) re-check signal every 2 min → flush queue
                             │ GPIO27
                             ▼
                  5V Relay ──► 12V Siren
```

---

## 6. Power for Each Load

| Load | Voltage | Source |
|------|---------|--------|
| Raspberry Pi 4 | 5V | USB-C supply (5V/3A) |
| Relay module, YF-S201, JSN-SR04T | 5V | Pi pins 2/4 |
| MCP3008, BME280, SEN0575, wind direction | 3.3V | Pi pins 1/17 |
| Pressure sensor loop | 15V | External 15V supply → sensor directly; return via PCB J4 |
| RS485 anemometer | 12V | External 12V, directly |
| A7670E / SIM7600 | 5V or 3.7-4.2V | Per module board |
| Siren | 12V | Battery via relay COM/NO |

---

## 7. Checklist Before First Power-On

```
Hardware:
[ ] SPI, I2C, UART enabled; dtoverlay=disable-bt; serial console off
[ ] No shorts (multimeter): 3V3–GND, 5V–GND, 3V3–5V
[ ] Battery− on J2-2 and 15V supply − on J4-2 (common ground; otherwise CH3/CH0 float)
[ ] 15V never on J4-1 directly — J4-1 is the sensor RETURN (15V there = 2.25W into R_BURDEN + dead MCP3008)
[ ] MCP3008 on 3.3V, socket notch = pin 1
[ ] 100Ω burden in the pressure loop
[ ] YF-S201 SIG and JSN ECHO through the dividers
[ ] Wind sensor TX → pin 10, RX → pin 8
[ ] Siren only through relay COM/NO, never near Pi pins
[ ] Only ONE modem; LTE + GNSS antennas; SIM inserted

Software:
[ ] ls /dev/spidev*    → /dev/spidev0.0
[ ] i2cdetect -y 1     → 1d and 76/77
[ ] ls -l /dev/serial0 → ttyAMA0
[ ] ls /dev/ttyUSB*    → modem + anemometer
[ ] python3 tests/test_all_sensors.py
[ ] python3 tests/test_offline_queue_integrity.py
[ ] python3 tests/test_relay_siren.py   (LOUD!)
[ ] python3 tests/test_sim_detector.py
```
