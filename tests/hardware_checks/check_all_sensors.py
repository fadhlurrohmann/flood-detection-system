"""
CHECK - Field check: every sensor once, then the modem, GPS, internet and API server.

Prints one summary table at the end: status, the key reading, and what to
check first when something failed. Takes about 2-3 minutes (AQI warm-up,
5 s pulse counts for wind and flow, and up to EFWS_GPS_TIMEOUT for a GPS fix).

The siren is NOT tested here (it is 120 dB): use check_relay_siren.py.
No data is sent to the server: the API check only asks whether it answers.

Before running, stop efws so the GPIO, SPI, I2C and serial ports are free:
  sudo systemctl stop efws

Usage:
  python3 tests/hardware_checks/check_all_sensors.py
  python3 tests/hardware_checks/check_all_sensors.py --skip-gps        # faster, no GPS fix
  python3 tests/hardware_checks/check_all_sensors.py --sensors-only    # no modem/GPS/network
  python3 tests/hardware_checks/check_all_sensors.py --gps-timeout 180
"""
import argparse
import importlib
import os
import shutil
import socket
import subprocess
import sys
import time
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config import settings

INTERNET_URL = "http://connectivitycheck.gstatic.com/generate_204"
OK, FAILED, WARN = "OK", "FAILED", "WARN"


# ─── Sensors ──────────────────────────────────────────────────────
# (name, module, class, read method, summary of a good reading, what to check on failure)
SENSORS = [
    ("Water pressure", "sensors.pressure", "PressureWaterSensor", "read",
     lambda r: f"depth {r['depth_m']} m, {r['current_ma']} mA",
     f"SPI on (ls /dev/spidev0.0), MCP3008 CH{settings.ADC_CHANNEL_PRESSURE}, "
     "12-24V loop supply, burden resistor, common GND"),
    ("Rainfall", "sensors.rainfall", "RainfallSensor", "read",
     lambda r: f"total {r['rainfall_total_mm']} mm, last hour {r['rainfall_last_hour_mm']} mm, "
               f"{r['tip_counter']} tips",
     f"i2cdetect -y 1 must show {settings.RAINFALL_I2C_ADDRESS:x}, SDA/SCL wiring, power"),
    ("Ultrasonic distance", "sensors.JSN_SR04T", "JSN_SR04T", "read",
     lambda r: f"{r * 100:.1f} cm",
     f"TRIG GPIO{settings.GPIO_JSN_TRIG} / ECHO GPIO{settings.GPIO_JSN_ECHO}, 5V supply, "
     "nothing closer than ~25 cm"),
    ("Water flow", "sensors.YF_S201", "YFS201", "read_flow_rate",
     lambda r: f"{r} L/min (0 is normal with no water)",
     f"GPIO{settings.GPIO_YF}, 5V supply"),
    ("Battery voltage", "sensors.battery", "BatterySensor", "read",
     lambda r: f"{r['voltage']} V, {r['percent']} %",
     f"SPI on, MCP3008 CH{settings.ADC_CHANNEL_BATTERY}, module GND to Pi GND"),
    ("BME280", "sensors.bme280_sensor", "BME280Sensor", "read",
     lambda r: f"{r['temperature_c']} °C, {r['humidity_percent']} %, {r['pressure_hpa']} hPa",
     f"i2cdetect -y 1 must show {settings.BME280_ADDRESS:x}, SDA/SCL wiring"),
    ("Wind speed", "sensors.wind_speed", "WindSpeedSensor", "read_wind_speed",
     lambda r: f"{r['speed_ms']} m/s, {r['pulse_count']} pulses (0 is normal with no wind)",
     f"GPIO{settings.GPIO_WIND_SPEED}, J14, LLC HV3->LV3"),
    ("Wind direction", "sensors.wind_direction", "WindDirectionSensor", "read",
     lambda r: f"{r['direction_abbr']} ({r['direction_name']})",
     f"{settings.WIND_DIR_PORT}, serial console off, dtoverlay=disable-bt, TX/RX not swapped"),
    ("Air quality", "sensors.aqi", "AQISensor", "read",
     lambda r: f"PM2.5 {r['pm25']}, PM10 {r['pm10']} ug/m3, ISPU {r['aqi']}",
     f"i2cdetect -y 1 must show {settings.AQI_I2C_ADDRESS:x}, SDA/SCL wiring, 3.3V"),
]


def check_sensor(name, module_name, class_name, read_method, summary, hint):
    sensor = None
    try:
        module = importlib.import_module(module_name)
        sensor = getattr(module, class_name)()
        if class_name == "AQISensor":
            print(f"  waiting {settings.AQI_WARMUP_SEC:g} s for the AQI warm-up...")
            time.sleep(settings.AQI_WARMUP_SEC)
        reading = getattr(sensor, read_method)()
        print(f"  raw: {reading}")
        if reading is None:
            return FAILED, "no reading", hint
        if isinstance(reading, dict):
            if reading.get("error"):
                return FAILED, str(reading["error"]), hint
            if reading.get("fault_open_loop") or reading.get("fault_out_of_range"):
                return FAILED, f"loop fault, {reading.get('current_ma')} mA", hint
        try:
            return OK, summary(reading), ""
        except (KeyError, TypeError, ValueError):
            return OK, str(reading), ""
    except Exception as error:
        return FAILED, f"{type(error).__name__}: {error}", hint
    finally:
        if sensor is not None and hasattr(sensor, "close"):
            try:
                sensor.close()
            except Exception:
                pass


# ─── Modem and GPS ────────────────────────────────────────────────
def parse_csq(response):
    """'+CSQ: 18,99' -> 18, or None when unknown."""
    try:
        rssi = int(response.split("+CSQ:")[1].split(",")[0])
    except (IndexError, ValueError):
        return None
    return None if rssi == 99 else rssi


def parse_creg(response):
    """'+CREG: 0,1' -> '1' (1 = home, 5 = roaming)."""
    try:
        return response.split("+CREG:")[1].split(",")[1].strip()[0]
    except IndexError:
        return None


def check_modem_and_gps(args, results):
    from communication.sim_detector import detect_sim

    print("\n  4G modem")
    try:
        sim = detect_sim()
    except Exception as error:
        results.append(("4G modem", FAILED, f"{type(error).__name__}: {error}",
                        "ls /dev/ttyUSB*, modem power, USB cable"))
        if not args.skip_gps:
            results.append(("GPS", FAILED, "no modem", "fix the modem first"))
        return

    try:
        if getattr(sim, "module", "") == "mock":
            results.append(("4G modem", WARN, "EFWS_RUN_MODE=mock, no real modem used",
                            "set EFWS_RUN_MODE=hardware in .env"))
        elif not sim.check_module():
            results.append(("4G modem", FAILED, f"{sim.port} does not answer AT",
                            "modem power, try check_a7670e.py --port"))
        else:
            rssi = parse_csq(sim.signal_quality())
            reg = parse_creg(sim.network_registration())
            text = f"{sim.module.upper()} on {sim.port}, signal " + \
                   (f"{rssi}/31" if rssi is not None else "unknown") + \
                   {"1": ", registered", "5": ", registered (roaming)"}.get(reg, ", NOT registered")
            print(f"  {text}")
            if reg not in ("1", "5"):
                results.append(("4G modem", FAILED, text, "SIM inserted and active, LTE antenna, "
                                "run check_a7670e.py for details"))
            elif rssi is None or rssi < 10:
                results.append(("4G modem", WARN, text, "weak signal: LTE antenna, move it higher"))
            else:
                results.append(("4G modem", OK, text, ""))

        if args.skip_gps:
            return
        print(f"\n  GPS (waiting up to {args.gps_timeout} s for a fix)")
        gps = sim.get_gps(timeout=args.gps_timeout)
        if gps.get("fix"):
            results.append(("GPS", OK, f"lat {gps['lat']:.6f}, lon {gps['lon']:.6f}", ""))
        else:
            results.append(("GPS", FAILED, gps.get("reason", "no fix"),
                            "GNSS antenna attached, open sky, or --gps-timeout 180"))
    except Exception as error:
        results.append(("4G modem / GPS", FAILED, f"{type(error).__name__}: {error}",
                        "run check_a7670e.py for details"))
    finally:
        sim.close()


# ─── Network: the same path main.py uses (the Pi's own network) ───
def route_interface(host):
    """Which network interface the Pi uses to reach `host` (Linux only), or None."""
    if not shutil.which("ip"):
        return None
    try:
        address = socket.getaddrinfo(host, None)[0][4][0]
        out = subprocess.run(["ip", "route", "get", address], capture_output=True,
                             text=True, timeout=5).stdout
        words = out.split()
        return words[words.index("dev") + 1]
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


CELLULAR_DRIVERS = ("rndis_host", "cdc_ether", "cdc_ncm", "qmi_wwan", "cdc_mbim", "option")


def is_cellular(interface):
    """True for the 4G modem's interface: wwan/ppp, or a USB network driver the modem uses (RNDIS/ECM)."""
    if interface.startswith(("wwan", "ppp")):
        return True
    driver = os.path.realpath(f"/sys/class/net/{interface}/device/driver")
    return os.path.basename(driver) in CELLULAR_DRIVERS


def describe_error(error):
    import requests
    if isinstance(error, requests.exceptions.SSLError):
        return "SSL certificate problem"
    if isinstance(error, requests.exceptions.Timeout):
        return "timed out"
    text = str(error)
    if "Name or service not known" in text or "NameResolution" in text or "getaddrinfo" in text:
        return "DNS failed (name not found)"
    if "refused" in text:
        return "connection refused (nothing listening at that address/port)"
    return type(error).__name__


def check_network(results):
    import requests

    print("\n  Internet")
    try:
        response = requests.get(INTERNET_URL, timeout=10)
        results.append(("Internet", OK, f"HTTP {response.status_code} from connectivitycheck.gstatic.com", ""))
        internet_ok = True
    except requests.exceptions.RequestException as error:
        results.append(("Internet", FAILED, describe_error(error),
                        "4G modem registered? ip addr (is there a wwan/usb/ppp interface?), "
                        "run check_internet.py"))
        internet_ok = False

    print("\n  API server")
    url = settings.API_BASE_URL
    host = urlparse(url).hostname or url
    interface = route_interface(host)
    via = f" via {interface}" if interface else ""
    try:
        response = requests.get(url, timeout=settings.API_TIMEOUT_SEC, verify=settings.API_VERIFY_SSL)
        text = f"{host} answered HTTP {response.status_code}{via}"
        if response.status_code >= 500:
            results.append(("API server", WARN, text, "the server itself has a problem"))
        else:
            results.append(("API server", OK, text, ""))
    except requests.exceptions.RequestException as error:
        hint = ("internet works, so: EFWS_API_URL in .env, server down?" if internet_ok
                else "fix the internet connection first")
        results.append(("API server", FAILED, f"{host}: {describe_error(error)}", hint))
        return

    if interface and not is_cellular(interface):
        results.append(("Network path", WARN, f"the Pi reaches the server via {interface}, not the 4G modem",
                        "disconnect WiFi/Ethernet and rerun to test the 4G path"))


# ─── Main ─────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Field check of every sensor and the connection.")
    parser.add_argument("--sensors-only", action="store_true", help="skip modem, GPS and network")
    parser.add_argument("--skip-gps", action="store_true", help="skip the GPS fix (saves up to a few minutes)")
    parser.add_argument("--gps-timeout", type=int, default=settings.GPS_TIMEOUT,
                        help=f"seconds to wait for a GPS fix (default {settings.GPS_TIMEOUT})")
    args = parser.parse_args()

    print("=" * 70)
    print("  FIELD CHECK")
    print("=" * 70)
    results = []

    for name, module_name, class_name, read_method, summary, hint in SENSORS:
        print(f"\n  {name}")
        status, text, fix = check_sensor(name, module_name, class_name, read_method, summary, hint)
        results.append((name, status, text, fix))
    try:
        from sensors.mcp3008 import close_mcp3008
        close_mcp3008()
    except Exception:
        pass

    if not args.sensors_only:
        check_modem_and_gps(args, results)
        check_network(results)

    print("\n" + "=" * 70)
    print("  SUMMARY")
    print("=" * 70)
    width = max(len(name) for name, *_ in results)
    for name, status, text, fix in results:
        text = " ".join(str(text).split())   # one line, even for multi-line error messages
        line = f"  {status:6s}  {name:{width}s}  {text}"
        if status != OK and fix:
            line += f"\n  {'':6s}  {'':{width}s}  -> check: {fix}"
        print(line)

    failed = [name for name, status, *_ in results if status == FAILED]
    warned = [name for name, status, *_ in results if status == WARN]
    print()
    if failed:
        print(f"  {len(failed)} FAILED: {', '.join(failed)}")
        print("  Run that device's own check_*.py for details (see docs/Pinout.md for wiring).")
        return 1
    if warned:
        print(f"  Everything works, with warnings: {', '.join(warned)}")
    else:
        print("  Everything works. Start the service: sudo systemctl start efws")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
