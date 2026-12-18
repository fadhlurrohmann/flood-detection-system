"""
Global configuration for EFWS.
All sensitive values are read from the .env file (via python-dotenv).
The .env file must NOT be committed to git — see .env.example for the template.
"""
import os
from pathlib import Path

from dotenv import load_dotenv


# ─── Find .env automatically (walk up the folders until it is found) ─────────
def _find_and_load_dotenv():
    """
    Look for the .env file starting from the location of settings.py, going up at most 2 levels.
    This way it does not matter how deep the project folder structure is.
    """
    search_start = Path(__file__).resolve().parent  # start from config/
    for candidate in [search_start, *search_start.parents[:2]]:
        env_file = candidate / ".env"
        if env_file.exists():
            load_dotenv(env_file, override=False)
            return search_start.parent
    # .env not found — load_dotenv still runs (reads system env vars only)
    load_dotenv(override=False)
    return search_start.parent   # project root (one level above config/)

_ROOT = _find_and_load_dotenv()


# ─── Helper ──────────────────────────────────────────────────────────────────
def _req(key: str) -> str:
    """Read a required env var. Raise a clear error if it is missing."""
    val = os.getenv(key)
    if not val:
        raise EnvironmentError(
            f"\n\n  ❌  Environment variable '{key}' was not found.\n"
            f"      Make sure the .env file exists in the project root and is filled in.\n"
            f"      Example: cp .env.example .env\n"
        )
    return val

def _opt(key: str, default: str = "") -> str:
    return os.getenv(key, default)

def _int(key: str, default: int) -> int:
    return int(os.getenv(key, str(default)))

def _float(key: str, default: float) -> float:
    return float(os.getenv(key, str(default)))

def _bool(key: str, default: bool = True) -> bool:
    return os.getenv(key, str(default)).lower() in ("1", "true", "yes")


# ─── Device Identity ─────────────────────────────────────────────────────────
DEVICE_ID    = _opt("EFWS_DEVICE_ID",    "FLOOD-JAM-TEST02")
DEVICE_TOKEN = _opt("EFWS_DEVICE_TOKEN", "test")
DEVICE_LOCATION = {
    "lat": _float("EFWS_LAT", 0.0),
    "lon": _float("EFWS_LON", 0.0),
}

# ─── Operating mode ──────────────────────────────────────────────────────────
RUN_MODE = _opt("EFWS_RUN_MODE", "hardware").lower()
if RUN_MODE not in ("hardware", "mock"):
    raise ValueError("EFWS_RUN_MODE must be hardware or mock")

# ─── I2C rainfall; BME280 address retained for future hardware tests ───────
I2C_BUS        = _int("EFWS_I2C_BUS", 1)
BME280_ADDRESS = int(_opt("EFWS_BME280_ADDR", "0x76"), 16)

# ─── SPI / MCP3008 (8-channel ADC, direct analog input, WITHOUT an LLC) ─────
# Hardware version: 1x MCP3008, 1x LLC (only for 5V digital signals → GPIO),
# submersible pressure sensor (4-20mA loop + burden resistor), DC 0-25V
# battery voltage sensor module, and a 4G modem (A7670E OR SIM7600 — auto-detect,
# only one is installed).
#
#   MCP3008 channel map:
#     CH0 : Pressure sensor via R_BURDEN — direct, WITHOUT an LLC (max ~2V)
#     CH3 : Voltage Sensor Module S  — direct (max ~2.9V)
#     CH1, CH4-CH7 : spare, not wired
#     CH2 : DAMAGED (reads ~2.92V even when grounded) — do not use
SPI_BUS          = _int("EFWS_SPI_BUS", 0)
SPI_DEVICE       = _int("EFWS_SPI_DEVICE", 0)
SPI_MAX_SPEED_HZ = _int("EFWS_SPI_SPEED", 1350000)
MCP3008_VREF     = _float("EFWS_MCP3008_VREF", 3.3)

ADC_CHANNEL_PRESSURE        = _int("EFWS_ADC_PRESSURE",      0)   # via R_BURDEN, no LLC
ADC_CHANNEL_BATTERY         = _int("EFWS_ADC_BATTERY",       3)   # voltage sensor module S, direct
# CH1, CH4-CH7 are not wired — physical spares on the MCP3008; CH2 is damaged

# ─── Gravity Rainfall Sensor (DFRobot SEN0575) ─────────────────────────────
RAINFALL_I2C_ADDRESS = int(_opt("EFWS_RAINFALL_ADDR", "0x1D"), 0)
# Read interval (seconds)
RAINFALL_READ_INTERVAL = 2

# SEN0460 particulate sensor; AQI uses the existing Indonesian ISPU calculation.
AQI_I2C_ADDRESS = int(_opt("EFWS_AQI_ADDR", "0x19"), 0)
AQI_WINDOW_SEC = _float("EFWS_AQI_WINDOW_SEC", 24 * 3600)
AQI_WARMUP_SEC = _float("EFWS_AQI_WARMUP_SEC", 30.0)
AQI_WAKE = _bool("EFWS_AQI_WAKE", False)

# ─── Battery — DC 0-25V Voltage Sensor Module ─────────────────────────────────
# V_battery = raw/1023 × MCP3008_VREF × BATTERY_DIVIDER_RATIO. Calibration: ratio = battery V (multimeter) / V at pin S.
BATTERY_DIVIDER_RATIO = _float("EFWS_BATTERY_DIVIDER_RATIO", 5.0)  # 30k/7.5k module
BATTERY_MAX_V        = _float("EFWS_BATTERY_MAX_V",        12.6)  # fully charged battery voltage (V)
BATTERY_MIN_V        = _float("EFWS_BATTERY_MIN_V",         9.0)  # empty battery voltage (V)

# ─── Submersible Pressure Sensor — 4-20mA loop ──────────────────────────────
# 2-wire loop-powered sensor, read via a precision burden resistor straight into the MCP3008 (no LLC)
# (see sensors/pressure.py for the calculation & wiring details).
PRESSURE_BURDEN_OHM = _float("EFWS_PRESSURE_BURDEN_OHM", 100)  # 4mA→0.4V, 20mA→2.0V
PRESSURE_MIN_MA     = _float("EFWS_PRESSURE_MIN_MA",       4.0)
PRESSURE_MAX_MA     = _float("EFWS_PRESSURE_MAX_MA",      20.0)
PRESSURE_RANGE_M    = _float("EFWS_PRESSURE_RANGE_M",      3.0)  # full sensor range, adjust to the datasheet
PRESSURE_ADC_REF_VOLTAGE = _float("EFWS_PRESSURE_ADC_REF_VOLTAGE",3.3)
# Each reading = trimmed mean of N ADC samples spread over N x interval (default 50 x 2ms = 0.1s,
# five 50Hz mains cycles). One raw sample jumped ~0.9mA (~20cm) on the prototype.
PRESSURE_SAMPLES             = _int("EFWS_PRESSURE_SAMPLES", 50)
PRESSURE_SAMPLE_INTERVAL_SEC = _float("EFWS_PRESSURE_SAMPLE_INTERVAL_SEC", 0.002)


GPIO_RELAY_SIREN  = _int("EFWS_GPIO_RELAY",  27)
# 5V relay module, usually active-LOW (IN LOW = relay closed = siren on).
# Set EFWS_RELAY_ACTIVE_LOW=false only if your module is active-HIGH.
GPIO_RELAY_ACTIVE_LOW = _bool("EFWS_RELAY_ACTIVE_LOW", True)
GPIO_STATUS_LED   = _int("EFWS_GPIO_LED",    23)


#-------- JSN-SR04T----------
GPIO_JSN_TRIG = _int("EFWS_JSN_TRIG", _int("EWF_JSN_TRIG", 22))
GPIO_JSN_ECHO = _int("EFWS_JSN_ECHO", _int("EWF_JSN_ECHO", 18))
JSN_MAX_DISTANCE_M = _float("EFWS_JSN_MAX_DISTANCE_M", 4.5)
# Height of the ultrasonic face above the same zero datum used for water depth.
# Leave unset until measured; distance is still reported, but no depth is inferred.
ULTRASONIC_MOUNT_HEIGHT_M = (
    _float("EFWS_ULTRASONIC_MOUNT_HEIGHT_M", 0)
    if _opt("EFWS_ULTRASONIC_MOUNT_HEIGHT_M") else None
)

#------- YF-S201-------------
GPIO_YF = _int("EFWS_GPIO_YF", _int("EWF_GPIO_YF", 16))
FLOW_PULSES_PER_LITER = _float("EFWS_FLOW_PULSES_PER_LITER", 12.0)

# ─── Wind speed: ZHAFIRA Hall-effect pulse anemometer ───────────────────────
# 5V SIG -> LLC HV3/LV3 -> GPIO6 (pin 31). See sensors/wind_speed.py.
# Placeholders until measured: radius = shaft centre to cup centre,
# pulses per revolution = magnets, factor = adjust against a reference meter.
GPIO_WIND_SPEED = _int("EFWS_GPIO_WIND_SPEED", 6)
ANEMOMETER_RADIUS_M = _float("EFWS_ANEM_RADIUS_M", 0.07)
ANEMOMETER_PULSES_PER_REV = _float("EFWS_ANEM_PULSES_PER_REV", 1.0)
ANEMOMETER_CAL_FACTOR = _float("EFWS_ANEM_CAL_FACTOR", 2.5)

# ─── UART wind-direction sensor ("*<1-8>#" text lines) ──────────────────────
# Wired to the Pi's GPIO UART: sensor TX -> GPIO15/RXD (pin 10), sensor RX -> GPIO14/TXD (pin 8).
WIND_DIR_PORT = _opt("EFWS_WIND_DIR_PORT", "/dev/serial0")
WIND_DIR_BAUDRATE = _int("EFWS_WIND_DIR_BAUDRATE", 9600)
WIND_DIR_TIMEOUT = _float("EFWS_WIND_DIR_TIMEOUT", 1.0)

# ─── A7670E / SIM7670E 4G LTE Cat-1 ──────────────────────────────────────────────────────────
A7670E_AT_PORT  = _opt("EFWS_SIM_PORT", "/dev/ttyUSB2")
A7670E_BAUDRATE = _int("EFWS_A7670E_BAUD", 115200)
APN              = _opt("EFWS_APN", "internet")
GPS_TIMEOUT = _int("EFWS_GPS_TIMEOUT", 90)
GPS_INTERVAL_SEC = _int("EFWS_GPS_INTERVAL", 180)

# ─── REST API ────────────────────────────────────────────────────────────────
API_BASE_URL       = _req("EFWS_API_URL")
# NOTE: the endpoint URLs are DELIBERATELY not defined as module
# constants, but through the dynamic functions below, so the URL in effect at
# runtime always uses the current EFWS_API_URL from the env — including when
# .env is changed and the service is restarted. There are 4 endpoints:
#   telemetry_endpoint()   -> /sensors/telemetry     (scheduled, carries remote config)
#   location_endpoint()    -> /sensors/location       (scheduled)
#   heartbeat_endpoint()   -> /sensors/heartbeat      (scheduled, carries commands)
#   command_ack_endpoint() -> /sensors/commands/ack   (event-driven, from commands)

def _base_url() -> str:
    return os.getenv("EFWS_API_URL", API_BASE_URL).rstrip("/")

def telemetry_endpoint() -> str:
    """Sensor data (waterLevel, rainfallLastHour, etc.); response carries config."""
    return _base_url() + "/sensors/telemetry"

def location_endpoint() -> str:
    """Update the device's GPS/fallback position."""
    return _base_url() + "/sensors/location"

def heartbeat_endpoint() -> str:
    """Health check + where the backend leaves 'commands' (e.g. Reboot)."""
    return _base_url() + "/sensors/heartbeat"

def command_ack_endpoint() -> str:
    """ACK of the result of executing a command received via heartbeat. Event-driven, not scheduled."""
    return _base_url() + "/sensors/commands/ack"

API_SECRET_KEY     = _opt("EFWS_API_KEY", "")
API_VERIFY_SSL     = _bool("EFWS_VERIFY_SSL", True)
API_TIMEOUT_SEC    = _int("EFWS_API_TIMEOUT", 10)
API_MAX_RETRIES    = _int("EFWS_API_RETRIES", 3)
API_RETRY_DELAY    = _int("EFWS_API_RETRY_DELAY", 5)

# ─── Local database ──────────────────────────────────────────────────────────
DB_PATH = _opt("EFWS_DB_PATH", str(_ROOT / "database" / "efws_data.db"))

# Local data retention -- rows in sensor_readings & api_queue (those already
# finished: delivered OR permanently discarded) older than this are
# automatically DELETED by a background thread (see main.py:
# EFWS._retention_loop). This deletes old ROWS inside the database,
# NOT the database file itself -- the tables & recent data stay.
DB_RETENTION_DAYS        = _int("EFWS_DB_RETENTION_DAYS", 3)
DB_RETENTION_CHECK_SEC   = _int("EFWS_DB_RETENTION_CHECK_SEC", 6 * 3600)  # check every 6 hours

# ─── Log files ───────────────────────────────────────────────────────────────
LOG_PATH = _opt("EFWS_LOG_PATH", str(_ROOT / "logs" / "efws.log"))

# ─── Timing ──────────────────────────────────────────────────────────────────
# Sensor read, local alarm evaluation, and local logging cadence.
SENSOR_READ_INTERVAL_SEC = _int("EFWS_READ_INTERVAL", 180)

# Routine SEND cycle (location+telemetry+heartbeat) in NORMAL conditions --
# DELIBERATELY separate from SENSOR_READ_INTERVAL_SEC: thresholds are still checked every
# 3 minutes (fast response in an emergency), but when everything is normal, the device
# only needs to report to the backend every ROUTINE_SEND_INTERVAL_SEC (default 360s).
# As soon as a threshold is crossed, send IMMEDIATELY at that moment
# ("emergency upload") without waiting for this routine schedule, and the routine schedule
# is reset from that point (because the backend has just received a report).
ROUTINE_SEND_INTERVAL_SEC = _int("EFWS_ROUTINE_SEND_INTERVAL_SEC", 360)

# Offline queue retry -- runs in a SEPARATE thread from the sensor read cycle
# (see main.py EFWS._flush_queue_loop), so it stays exactly every 2 minutes
# even though the read cycle is now 3 minutes.
EFWS_CONNECTIVITY_CHECK_SEC = _int("EFWS_CONNECTIVITY_CHECK_SEC", 120)

# ─── Command executor (endpoint 4: /sensors/commands/ack) ──────────────────
# Delay before actually restarting after a "Reboot" command is received.
# Why a delay is needed: this process must get to SEND the SUCCESS ack first
# before systemctl restart kills the running Python process.
# See main.py: EFWS._cmd_reboot() for details.
COMMAND_REBOOT_DELAY_SEC = _int("EFWS_REBOOT_DELAY_SEC", 5)

# ─── Threshold file ──────────────────────────────────────────────────────────
THRESHOLDS_PATH = str(_ROOT / "config" / "thresholds.json")

for _key, _value in {
    "EFWS_READ_INTERVAL": SENSOR_READ_INTERVAL_SEC,
    "EFWS_ROUTINE_SEND_INTERVAL_SEC": ROUTINE_SEND_INTERVAL_SEC,
    "EFWS_CONNECTIVITY_CHECK_SEC": EFWS_CONNECTIVITY_CHECK_SEC,
    "EFWS_DB_RETENTION_DAYS": DB_RETENTION_DAYS,
    "EFWS_DB_RETENTION_CHECK_SEC": DB_RETENTION_CHECK_SEC,
    "EFWS_GPS_TIMEOUT": GPS_TIMEOUT,
    "EFWS_GPS_INTERVAL": GPS_INTERVAL_SEC,
    "EFWS_API_TIMEOUT": API_TIMEOUT_SEC,
    "EFWS_API_RETRIES": API_MAX_RETRIES,
}.items():
    if _value <= 0:
        raise ValueError(f"{_key} must be positive")
