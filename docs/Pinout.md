# EFWS wiring guide (EFWS HAT PCB v1.1)

Follow the steps in order. Every connector on the PCB has its pin names printed next
to it: **match the printed name, not the wire colour** (colours vary between sellers).

- PCB details: [PCB.md](PCB.md). Power details: [PowerSystem.md](PowerSystem.md).
- This guide is for the board printed **EFWS HAT v1.1**. On v1.0 the two LLC sockets
  are swapped and there are no AQI or wind-speed connectors.
- Wind speed uses the 3-wire ZHAFIRA pulse anemometer, not an RS485 anemometer.

## Rules that prevent damage

1. **Power everything off before touching a wire** (unplug USB-C, disconnect the battery).
2. **12V and 15V never go to the PCB or the Pi.** Not to J2, J4, J14 or anywhere else.
3. Pi GPIO pins and MCP3008 inputs accept **0 to 3.3V only**.
4. Only the three 5V digital signals (YF-S201, JSN ECHO, anemometer) go through the LLC. Analog
   signals (pressure, battery) must **not** go through it.
5. Never feed 5V into the PCB. The Pi powers the PCB.

## Step 1: Fit the parts on the PCB

| Part | How |
|---|---|
| MCP3008 (U1) | Notch on the chip matches the notch printed on the board (left side) |
| LLC module | Sits across J12 and J5. Its **LV** row goes in **J12 (left)**, its **HV** row in **J5 (right)**. Every label on the module must match the label printed beside the socket |
| PCB on the Pi | The socket under the PCB covers all 40 Pi pins. Check that it is not shifted by one pin |

If the LLC labels do not match the printed labels, do not plug it in.

## Step 2: Connect the sensors

Sensor wires go to the PCB pin with the printed name shown here. The last column is for
checking with a multimeter, or for wiring without the PCB.

### J6: BME280 (temperature, humidity, pressure)

| PCB pin | Sensor pin | Pi pin |
|---|---|---|
| 3V3 | VIN / VCC | 1 |
| GND | GND | any GND |
| SCL | SCL | 5 (GPIO3) |
| SDA | SDA | 3 (GPIO2) |

### J7: RAIN, DFRobot SEN0575

| PCB pin | Sensor wire | Pi pin |
|---|---|---|
| 3V3 | VCC / + | 1 |
| GND | GND / − | any GND |
| SCL | SCL / C | 5 (GPIO3) |
| SDA | SDA / D | 3 (GPIO2) |

### J13: AQI, DFRobot SEN0460

| PCB pin | Sensor wire | Pi pin |
|---|---|---|
| 3V3 | + | 1 |
| GND | − | any GND |
| SCL | C | 5 (GPIO3) |
| SDA | D | 3 (GPIO2) |

Supply is 3.3V, as in `sensors/aqi.py`. Some sellers list this sensor as 5V only, so
test it on 3.3V before installing it. Its data lines must never exceed 3.3V.

J6, J7 and J13 share the same I2C bus. That is fine, the addresses differ.

### J8: WIND DIR (wind direction, UART)

The names printed on the PCB are the **sensor's** own pins, so TX goes to TX.

| PCB pin | Sensor wire | Pi pin |
|---|---|---|
| 3V3 | VCC (usually red) | 1 |
| GND | GND (usually black) | any GND |
| TX | TX (usually yellow) | 10 (GPIO15, Pi RXD) |
| RX | RX (usually green) | 8 (GPIO14, Pi TXD) |

### J14: WIND SPD (ZHAFIRA anemometer, 3 wires, 5V)

| PCB pin | Anemometer wire | Pi pin |
|---|---|---|
| 5V | VCC | 2 / 4 |
| GND | GND | any GND |
| SIG | OUT / signal | 31 (GPIO6), **through LLC** HV3 → LV3 |

- Match the labels on the anemometer, not the wire colours.
- The signal is 5V pulses (one per magnet pass), so it must go through the LLC.
- Never power it from 3V3: its Hall sensor needs 5V.
- Spin the cups by hand during the test; still air reads 0 m/s.

### J9: JSN-SR04T (ultrasonic distance)

| PCB pin | Module pin | Pi pin |
|---|---|---|
| 5V | 5V | 2 / 4 |
| TRIG | TRIG | 15 (GPIO22), direct |
| ECHO | ECHO | 12 (GPIO18), **through LLC** HV2 → LV2 |
| GND | GND | any GND |

The module must be in trigger/echo mode (its default).

### J10: YF-S201 (water flow)

| PCB pin | Sensor wire | Pi pin |
|---|---|---|
| 5V | red | 2 / 4 |
| GND | black | any GND |
| SIG | yellow | 36 (GPIO16), **through LLC** HV1 → LV1 |

### J4: LOOP (submersible pressure sensor, 4-20mA)

```
15V supply (+) --> sensor V+                    (this wire never touches the PCB)
sensor return  --> J4 RET                       (100 ohm to GND, read by MCP3008 CH0)
15V supply (−) --> J4 15V-
```

**J4 RET is only for the sensor's return wire.** 15V on RET destroys the MCP3008.
Check the sensor datasheet for the correct loop voltage.

### J2: BATT (battery voltage sensor module, 0-25V type)

The battery goes to the **module**. The module goes to the PCB.

| From | To |
|---|---|
| Battery + | Module input terminal VCC / + |
| Battery − | Module input terminal GND / − |
| Module output pin **S** | J2 **S** (MCP3008 CH3) |
| Module output pin **−** | J2 **GND** |
| Module output pin **+** | Leave empty |

**Never connect the battery directly to J2.** The module divides by 5, so S is 2.88V at
14.4V. The battery must stay below 16.5V (3.3V at S).

## Step 3: Connect the relay and siren

| From | To | Pi pin |
|---|---|---|
| J3 **5V** | Relay VCC | 2 / 4 |
| J3 **GND** | Relay GND | any GND |
| J3 **IN** | Relay IN | 13 (GPIO27) |
| Battery + | Fuse (sized for the siren), then relay **COM** | |
| Relay **NO** | Siren + | |
| Siren − | Battery − | |

Use NO, not NC. The default is active-LOW; for an active-HIGH module set
`EFWS_RELAY_ACTIVE_LOW=false`. Some 5V relay modules do not switch off with a 3.3V
signal, so test on/off before connecting the siren.

## Step 4: Connect the modem

Plug in **one** 4G modem (A7670E or SIM7600) by USB. Fit the LTE and GNSS antennas and
the SIM card before powering it. See [the modem guide](Setup-SIM7600E%20%26%20SIM7670.md).

## Step 5: Check with a multimeter, power still off

- [ ] No short (no beep): 3V3 to GND, 5V to GND, 3V3 to 5V
- [ ] LLC: LV row in J12 (left), HV row in J5 (right)
- [ ] MCP3008 notch on the left
- [ ] J4 RET holds only the sensor return wire; 15V− is on J4 15V-
- [ ] J2 goes to the module's output side, not to the battery
- [ ] No 12V or 15V wire on the PCB
- [ ] Anemometer on J14: VCC on 5V, OUT on SIG
- [ ] Siren runs only through relay COM/NO

## Step 6: First power-on

1. Remove the LLC. Leave the battery module, 15V supply and siren disconnected.
2. Plug in USB-C. Measure on the PCB: J6 3V3 = about 3.3V, J9 5V = about 5V,
   J12 LV = about 3.3V, J5 HV = about 5V.
3. Power off, plug in the LLC and power on. If a part gets hot, unplug at once.
4. Power the 15V supply and measure J4 RET to GND: 0.4 to 2.0V. Above 2.0V, switch off.
5. Connect the battery module with its **S wire off J2**. Measure S to GND: it must be
   below 3.3V. Power off, connect S to J2, then power on.

## Step 7: Set up the Pi and test

One-time setup:

```bash
sudo raspi-config
# Interface Options -> SPI -> Yes
# Interface Options -> I2C -> Yes
# Interface Options -> Serial Port -> login shell: No, serial hardware: Yes
sudo reboot
```

Bluetooth stays on (Bluetooth keyboard for debugging), so wind direction uses the mini UART,
`ttyS0`. That works for this sensor. Only on a unit that will never need Bluetooth, add
`dtoverlay=disable-bt` to `/boot/firmware/config.txt` to move the full UART (`ttyAMA0`) to
GPIO14/15.

Then check:

```bash
ls /dev/spidev0.0        # must exist (MCP3008)
i2cdetect -y 1           # 19 = AQI, 1d = rain, 76 or 77 = BME280
ls -l /dev/serial0       # must exist: ttyS0 (Bluetooth on) or ttyAMA0 (disable-bt)
ls /dev/ttyUSB*          # modem ports
python3 tests/hardware_checks/check_all_sensors.py
python3 tests/hardware_checks/check_relay_siren.py   # LOUD
```

Also check in `.env`:

| Setting | Value |
|---|---|
| `EFWS_ANEM_RADIUS_M` | Shaft centre to cup centre, in metres (default 0.07, measure it) |
| `EFWS_ANEM_PULSES_PER_REV` | Turn the cups slowly once and count the pulses (default 1) |
| `EFWS_ANEM_CAL_FACTOR` | Adjust until it matches a handheld anemometer (default 2.5) |
| `EFWS_BME280_ADDR` | `0x76` or `0x77`, as shown by `i2cdetect` |
| `EFWS_PRESSURE_RANGE_M` | From the pressure sensor label (default 3.0) |
| `EFWS_BATTERY_DIVIDER_RATIO` | Battery voltage ÷ voltage at S (default 5.0) |
| `EFWS_FLOW_PULSES_PER_LITER` | Calibrate with a measured volume (default 12) |

## Quick fault table

| Symptom | Check |
|---|---|
| `i2cdetect` shows nothing | I2C enabled? SDA and SCL swapped? |
| Only AQI (19) is missing | + and − wires; whether the sensor needs a 5V supply (check that its data lines stay at 3.3V first) |
| No flow or no distance | LLC fitted? LV on the left, HV on the right? |
| `/dev/serial0` missing | Serial hardware not enabled in raspi-config, or no reboot since |
| Wind direction empty or garbled | Serial login shell off? TX on TX? Still garbled on `ttyS0`: use `disable-bt` if Bluetooth is not needed |
| Wind speed always 0 | Spinning the cups? VCC on 5V? OUT on SIG? LLC fitted? |
| Wind speed wrong | Calibrate radius, pulses per revolution and factor in `.env`. Below 1.5 m/s it cannot measure reliably |
| Pressure reads about 0mA | Broken loop wire or 15V supply off. This does not mean the tank is empty |
| Battery reads wrong | Module − on J2 GND? Calibrate the divider ratio |
| Siren always on | `EFWS_RELAY_ACTIVE_LOW` wrong, NC used instead of NO, or a relay that needs a 5V signal |

## Full Pi pin map

| Pi pin | BCM | Used for |
|---|---|---|
| 1 | 3.3V | All 3V3 pins, MCP3008 VDD/VREF, LLC LV |
| 2, 4 | 5V | Relay, JSN, YF-S201, anemometer, LLC HV |
| 3 | GPIO2 | I2C SDA: BME280, rain, AQI |
| 5 | GPIO3 | I2C SCL: BME280, rain, AQI |
| 8 | GPIO14 | Pi TXD → wind direction RX |
| 10 | GPIO15 | Pi RXD ← wind direction TX |
| 12 | GPIO18 | JSN ECHO (from LLC LV2) |
| 13 | GPIO27 | Relay IN |
| 15 | GPIO22 | JSN TRIG |
| 31 | GPIO6 | Anemometer pulses (from LLC LV3) |
| 19 | GPIO10 | MCP3008 DIN (chip pin 11) |
| 21 | GPIO9 | MCP3008 DOUT (chip pin 12) |
| 23 | GPIO11 | MCP3008 CLK (chip pin 13) |
| 24 | GPIO8 | MCP3008 CS (chip pin 10) |
| 36 | GPIO16 | YF-S201 pulses (from LLC LV1) |
| 6, 9, 14, 20, 25, 30, 34, 39 | GND | Common ground |
| USB | | 4G modem |

Pin 17 (3.3V) and all other GPIO pins are not used. The software can drive a status LED
on GPIO23 (pin 16), but the PCB has no LED.

MCP3008: CH0 = pressure, CH3 = battery, the rest are unused. CH2 was damaged on the
prototype's chip.
