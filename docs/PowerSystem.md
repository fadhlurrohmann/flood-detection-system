# EFWS — Power System

The external supplies (12V battery, 15V, 5V USB-C) are provided by the site setup
and are outside the scope of the PCB. **No 12V or 15V power rail exists on the
PCB.** The PCB is powered only from the Pi header (5V and 3.3V). It touches the
external supplies in exactly two places, both for measurement:

| PCB terminal | Wire | Why | Current |
|--------------|------|-----|---------|
| J2 "BATT SENSE" | Battery+ → J2-1, Battery− → J2-2 | 30k/7.5k divider → MCP3008 CH3 reads battery voltage | < 1mA |
| J4 "LOOP" | Pressure sensor return → J4-1, 15V supply − → J4-2 | Loop current must flow through the on-board 100Ω burden → CH0 | 4-20mA |

```
 12V battery ─┬─(+)─► relay module COM, NO ─► Siren (+); Siren (−) ─► battery−   (off-board)
              ├─(+)─► RS485 anemometer VCC                                          (off-board)
              └─(+/−)► PCB J2 BATT SENSE (measurement only)

 15V supply ──(+)─► pressure sensor V+                                              (off-board)
                    sensor return ─► PCB J4-1 ─ 100Ω ─ GND
              (−) ─► PCB J4-2 (GND)

 5V USB-C supply ──► Raspberry Pi 4
                       ├─ header 5V  (pins 2/4)  ─► relay module VCC, YF-S201, JSN-SR04T
                       ├─ header 3.3V (pins 1/17) ─► MCP3008, BME280, SEN0575, wind direction
                       └─ header GND ═══ PCB GND ═══ J2-2 ═══ J4-2   (one common ground)
```

## Rules

1. **Do not feed 5V into the PCB.** Never connect a second 5V source to header
   pins 2/4 while the Pi's USB-C is plugged in.
2. **Common ground is mandatory.** Battery− (J2-2) and the 15V supply − (J4-2) must
   both reach PCB GND, otherwise CH3 and CH0 read nonsense.
3. **J4-1 is the sensor *return*, never the 15V itself.** 15V directly on J4-1
   puts 150mA / 2.25W into the 100Ω burden and 15V into MCP3008 CH0 (destroys it).
   There are no protection parts on the board, so check this before power-on.

## Current budget (PCB, from the Pi header)

| Rail | Loads | Typical |
|------|-------|---------|
| 5V | relay module ~70-90mA, JSN-SR04T ~30mA, YF-S201 ~15mA | ~140mA |
| 3.3V | MCP3008 <1mA, BME280 ~1mA, SEN0575 + wind direction ~a few-20mA | <50mA |

Watch out: the **4G modem on USB** can draw ~2A peaks while transmitting. Pi 4's
USB ports share a 1.2A limit. If the modem resets or the Pi shows the undervoltage
warning (`vcgencmd get_throttled` ≠ `0x0`), give the modem board its own 5V supply.

## Battery settings (.env)

| Variable | LiFePO4 4S (12.8V) | 3S Li-ion |
|----------|--------------------|-----------|
| `EFWS_BATTERY_MAX_V` | 14.4 | 12.6 |
| `EFWS_BATTERY_MIN_V` | 10.0 | 9.0 |
| `EFWS_BATTERY_DIVIDER_RATIO` | 5.0 (calibrate) | 5.0 (calibrate) |
