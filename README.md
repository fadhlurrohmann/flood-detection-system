# Forest Fire Early Warning System (EFWS)

IoT-based Flood Early Warning System using Raspberry Pi 4.

## Features

- Temperature & Humidity Monitoring (BME280)
- Water Level Monitoring (submersible pressure sensor, 4-20mA loop)
- Wind Speed Monitoring (RS485 Anemometer)
- Battery Voltage Monitoring (DC 0-25V sensor module)
- 4G Communication (A7670E or SIM7600, auto-detected)
- REST API telemetry with local offline queue (SQLite) — data always
  saved locally first, sent immediately, auto-retried every 2 minutes
  while offline
- Local Alarm System (relay + siren, real-time — not network dependent)
- Solar Powered Operation

## Hardware

- Raspberry Pi 4 Model B + EFWS HAT PCB (`docs/PCB.md`)
- MCP3008 ADC (SPI), on the PCB
- BME280 + DFRobot SEN0575 rainfall (I2C)
- Submersible pressure sensor (4-20mA loop, water level)
- JSN-SR04T ultrasonic, YF-S201 water flow (5V signals via on-board dividers)
- UART wind-direction sensor, RS485 anemometer (USB)
- Battery voltage via on-board divider
- A7670E or SIM7600 4G LTE (USB, only one installed at a time)
- LiFePO4 Battery + Solar Panel (`docs/PowerSystem.md`)
- 5V relay module + 12V Siren (local alarm)

See `docs/Pinout.md` for full wiring reference.

## Project Structure

```text
efws/
├── sensors/        # sensor drivers + mock_sensors.py for testing without hardware
├── communication/  # SIM auto-detect, REST API publisher (offline queue)
├── database/       # SQLite local logger + offline queue
├── alarm/          # relay/siren controller
├── config/         # settings.py + thresholds.json (local siren triggering only)
├── docs/           # Pinout, Architecture, Deployment guides
├── tests/          # per-component + integration tests
├── logs/
└── main.py
```
