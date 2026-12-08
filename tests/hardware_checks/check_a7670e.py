"""
TEST 8 — A7670E / SIM7670E (LTE Cat-1 4G + GNSS) Diagnostic Test

Full check: serial connection, basic AT, SIM card, signal quality, GPS fix,
and the internet data connection status (brought up via ModemManager/NetworkManager,
not directly through AT - see docs/DEPLOYMENT.md).

Usage:
  python3 tests/hardware_checks/check_a7670e.py
  python3 tests/hardware_checks/check_a7670e.py --port /dev/ttyUSB2
  python3 tests/hardware_checks/check_a7670e.py --port /dev/ttyUSB2 --gps-timeout 120
  python3 tests/hardware_checks/check_a7670e.py --skip-gps
"""
import sys
import re
import time
import argparse
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import serial
import serial.tools.list_ports

OK, FAIL, WARN, INFO = "[OK]  ", "[FAIL]", "[WARN]", "[INFO]"
SEP = "-" * 60


def header(title):
    print(f"\n{SEP}\n  {title}\n{SEP}")


def result(status, label, value=""):
    val = f"  -> {value}" if value else ""
    print(f"  {status} {label}{val}")


def send_at(ser, cmd, wait=1.5):
    ser.reset_input_buffer()
    ser.write((cmd + "\r\n").encode())
    time.sleep(wait)
    raw = ser.read(ser.in_waiting or 1)
    return raw.decode(errors="ignore").strip()


def test_find_port(preferred=None):
    header("TEST 1: Serial Port Detection")
    ports = list(serial.tools.list_ports.comports())
    if not ports:
        result(FAIL, "No serial port detected.")
        print("  Make sure the A7670E/SIM7670E is attached and the driver is installed.")
        print("  Try: ls /dev/ttyUSB*")
        return None

    print(f"  Detected ports ({len(ports)}):")
    for p in ports:
        print(f"    {p.device:20s} | {p.description}")

    candidates = [p.device for p in ports if "USB" in p.device]
    priority = ["/dev/ttyUSB2", "/dev/ttyUSB3", "/dev/ttyUSB1", "/dev/ttyUSB0"]

    chosen = preferred if preferred in [p.device for p in ports] else None
    if not chosen:
        for c in priority:
            if c in candidates:
                chosen = c
                break
        if not chosen and candidates:
            chosen = candidates[0]

    if chosen:
        result(OK, f"Will use port: {chosen}")
    else:
        result(FAIL, "No /dev/ttyUSB* found.")
    return chosen


def test_basic_at(ser):
    header("TEST 2: Serial Connection & Basic AT Commands")
    resp = send_at(ser, "AT")
    if "OK" in resp:
        result(OK, "AT command", "module responds")
    else:
        result(FAIL, "AT command does not respond.", f"raw: {resp!r}")
        print("\n  Possible causes:")
        print("  - Wrong port (try --port /dev/ttyUSB1 or ttyUSB3)")
        print("  - Wrong baudrate (default 115200)")
        print("  - Module not powered on / power issue")
        return False

    resp = send_at(ser, "ATI")
    result(INFO, "Module info:", resp.replace("\r\n", " | "))
    resp = send_at(ser, "AT+CGSN")
    imei = re.search(r"\d{15}", resp)
    result(OK if imei else WARN, "IMEI:", imei.group() if imei else f"raw: {resp!r}")
    return True


def test_sim_card(ser):
    header("TEST 3: SIM Card")
    resp = send_at(ser, "AT+CIMI")
    imsi = re.search(r"\d{10,15}", resp)
    if imsi:
        result(OK, "SIM inserted. IMSI:", imsi.group())
    else:
        result(FAIL, "SIM not detected or not unlocked yet.")
        return False

    resp = send_at(ser, "AT+CPIN?")
    if "READY" in resp:
        result(OK, "SIM PIN status: READY")
    elif "SIM PIN" in resp:
        result(FAIL, "SIM is still PIN-locked!")
        return False
    else:
        result(WARN, "PIN status:", resp)

    resp = send_at(ser, "AT+COPS?", wait=3)
    op = re.search(r'\+COPS: \d+,\d+,"([^"]+)"', resp)
    result(OK if op else WARN, "Operator:", op.group(1) if op else f"raw: {resp}")
    return True


def test_signal(ser):
    header("TEST 4: Signal Quality")
    resp = send_at(ser, "AT+CREG?")
    creg = re.search(r"\+CREG: \d+,(\d+)", resp)
    reg_status = {
        "0": "Not registered, not searching", "1": "Registered (home network)",
        "2": "Searching for a network...", "3": "Registration denied", "5": "Registered (roaming)",
    }
    if creg:
        stat = creg.group(1)
        icon = OK if stat in ("1", "5") else WARN if stat == "2" else FAIL
        result(icon, "Network registration:", reg_status.get(stat, f"Status {stat}"))
    else:
        result(WARN, "Could not read the registration status")

    resp = send_at(ser, "AT+CSQ")
    csq = re.search(r"\+CSQ: (\d+),(\d+)", resp)
    if csq:
        rssi = int(csq.group(1))
        if rssi == 99:
            result(WARN, "Signal: unknown (99) - make sure the LTE antenna is attached")
        else:
            dbm = -113 + (rssi * 2)
            level = "Weak" if rssi < 10 else "Medium" if rssi < 20 else "Strong"
            result(OK if rssi >= 10 else WARN, f"Signal: RSSI={rssi}/31, ~{dbm}dBm", level)
    else:
        result(FAIL, "Could not read the signal quality")
        return False
    return True


def test_gps(ser, timeout=90):
    header(f"TEST 5: GNSS/GPS (timeout {timeout}s, A7670E/SIM7670E command set)")
    print("  Make sure the GNSS antenna is attached and the sky is open.")
    print("  A cold start can take 15-60 seconds.\n")

    # The A7670E/SIM7670E uses AT+CGNSSPWR=1 (the older SIM7600 module uses AT+CGPS=1 — different!)
    resp = send_at(ser, "AT+CGNSSPWR=1", wait=2)
    if "OK" in resp or "READY" in resp:
        result(OK, "GNSS engine ON")
    else:
        result(FAIL, "GNSS engine failed to turn on:", repr(resp))
        return False

    elapsed, interval = 0, 3
    print(f"  Polling AT+CGPSINFO every {interval}s...")
    while elapsed < timeout:
        resp = send_at(ser, "AT+CGPSINFO", wait=1)
        match = re.search(r"\+CGPSINFO:\s*([^\r\n]+)", resp)
        if match:
            parts = [p.strip() for p in match.group(1).split(",")]
            if len(parts) >= 9 and parts[0] != "":
                try:
                    def nmea_to_dd(nmea, direction):
                        dot = nmea.index(".")
                        dd = float(nmea[:dot - 2]) + float(nmea[dot - 2:]) / 60.0
                        return round(-dd if direction in ("S", "W") else dd, 6)

                    lat = nmea_to_dd(parts[0], parts[1])
                    lon = nmea_to_dd(parts[2], parts[3])
                    alt = float(parts[6]) if parts[6] else 0
                    print()
                    result(OK, "GPS FIX SUCCEEDED!")
                    print(f"\n  {'Latitude':<15}: {lat}")
                    print(f"  {'Longitude':<15}: {lon}")
                    print(f"  {'Altitude':<15}: {alt} m")
                    print(f"\n  Google Maps: https://maps.google.com/?q={lat},{lon}")
                    return True
                except Exception as e:
                    result(WARN, f"Parse error: {e}")
        sys.stdout.write(f"\r  [{elapsed:3d}s/{timeout}s] Waiting for a fix...")
        sys.stdout.flush()
        time.sleep(interval)
        elapsed += interval + 1
    print()
    result(FAIL, f"GPS timeout after {timeout}s.")
    print("\n  Tips: move somewhere open (near a window/outdoors), or add --gps-timeout 180")
    return False


def test_data_connection(ser, apn="internet"):
    """Read-only: reports the APN and the IP, never changes the modem's settings."""
    header("TEST 6: Internet Data Connection Status")
    resp = send_at(ser, "AT+CGDCONT?", wait=2)
    current = re.search(r'\+CGDCONT: 1,"[^"]*","([^"]*)"', resp)
    if current:
        same = current.group(1).lower() == apn.lower()
        result(OK if same else WARN, "APN (context 1):", current.group(1))
        if not same:
            result(INFO, f"Expected '{apn}' (--apn). This check does not change it. To set it on purpose: "
                         f'AT+CGDCONT=1,"IP","{apn}" for the USB (RNDIS) uplink, '
                         "or the NetworkManager GSM profile when using gsm_connect.sh.")
    else:
        result(WARN, "Could not read the APN", repr(resp))

    resp = send_at(ser, "AT+CGPADDR=1", wait=2)
    ip = re.search(r"(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})", resp)
    if ip and ip.group(1) != "0.0.0.0":
        result(OK, "IP address active:", ip.group(1))
        return True
    result(FAIL, "No IP address: the modem has no data connection")
    print("  Check: APN above, SIM data plan, signal; "
          "internet usually runs via ModemManager (mmcli -L, ip addr show)")
    return False


def main():
    parser = argparse.ArgumentParser(description="A7670E/SIM7670E Diagnostic Test")
    parser.add_argument("--port", default=None)
    parser.add_argument("--baudrate", default=115200, type=int)
    parser.add_argument("--gps-timeout", default=90, type=int)
    parser.add_argument("--apn", default="internet")
    parser.add_argument("--skip-gps", action="store_true")
    args = parser.parse_args()

    print("\n" + "=" * 60)
    print("  A7670E / SIM7670E Diagnostic Test")
    print("=" * 60)

    port = test_find_port(args.port)
    if not port:
        sys.exit(1)

    try:
        ser = serial.Serial(port, args.baudrate, timeout=2)
        result(OK, f"Serial opened: {port} @ {args.baudrate} baud")
    except Exception as e:
        result(FAIL, f"Failed to open the serial port: {e}")
        print(f"\n  Try: sudo chmod 666 {port}")
        sys.exit(1)

    passed, total = 0, 0
    try:
        for fn, args_ in [(test_basic_at, (ser,)), (test_sim_card, (ser,)), (test_signal, (ser,))]:
            total += 1
            if fn(*args_):
                passed += 1

        if not args.skip_gps:
            total += 1
            if test_gps(ser, timeout=args.gps_timeout):
                passed += 1
        else:
            print(f"\n{INFO} GPS test skipped (--skip-gps)")

        total += 1
        if test_data_connection(ser, apn=args.apn):
            passed += 1
    finally:
        ser.close()

    header(f"SUMMARY: {passed}/{total} tests passed")
    if passed == total:
        print("  All tests PASSED. The module is ready to use.\n")
    elif passed >= total - 1:
        print("  Almost all tests passed. Check the warnings above.\n")
    else:
        print("  Some tests FAILED. Resolve the problems above.\n")
        print("  Extra debug: ls -la /dev/ttyUSB* | dmesg | grep ttyUSB | "
              "sudo systemctl status ModemManager")


if __name__ == "__main__":
    main()
