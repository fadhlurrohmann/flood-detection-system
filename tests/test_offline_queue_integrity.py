"""
TEST - Offline queue integrity when the signal is lost.

Goal: make sure the payload saved to the SQLite api_queue while the API is
unreachable (4G signal lost / EFWS_API_URL unreachable) does NOT change
in the slightest from the original payload - both when saved and when re-sent
(flushed) after the signal returns. This matters because the sensor data at the
time of the event (e.g. a critical level) must reach the server AS-IS, not
reconstructed/recomputed from sensor values that have since changed.

How the test works:
  1. Make every POST fail without contacting any URL (monkeypatched _post_once).
  2. Send one sample payload through APIPublisher.send_telemetry() (must fail
     and automatically go into the queue).
  3. Fetch the queue item back from the DB, compare it (deep equality) with the
     original payload.
  4. Simulate the signal returning (force online=True) then flush_queue() and
     make sure the payload that is re-POSTed is exactly the original payload.

Usage: python3 tests/test_offline_queue_integrity.py
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("EFWS_API_URL", "http://127.0.0.1:1/unreachable-for-test")

from config import settings
from communication.api_publisher import APIPublisher
from database.db_manager import DBManager

SAMPLE_PAYLOAD = {
    "deviceId":    "DEV-TEST-QUEUE",
    "deviceToken": "test",
    "telemetry": [{
        "timestamp":            "2026-07-07T00:00:00.000Z",
        "bme_temp_c": 25.0,
        "bme_humidity_pct": 65.0,
        "bme_pressure_hpa": 1012.0,
        "sps_depth_m": 2.1,
        "sps_pressure_bar": 0.2059,
        "wind_speed_ms": 3.2,
        "wind_dir": "NE",
        "flow_lpm": 5.0,
        "distance_m": 0.9,
        "battery_pct": 85.0,
        "rainfall": 35.0,
        "pm1": 6,
        "pm25": 8,
        "pm10": 11,
        "aqi": 26,
        "aqi_provisional": True,
    }]
}


class OfflineQueueIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = DBManager(db_path=os.path.join(self.tmp.name, "queue.db"))
        self.api = APIPublisher()
        # restored afterwards so other test files see the real setting
        self.previous_retry_delay = settings.API_RETRY_DELAY
        settings.API_RETRY_DELAY = 0

    def tearDown(self):
        settings.API_RETRY_DELAY = self.previous_retry_delay
        self.api.close()
        self.db.close()
        self.tmp.cleanup()

    def test_payload_survives_queue_and_flush_unchanged(self):
        # 1) Signal lost: the send must fail and go into the queue.
        # _post_once returns (delivered, status_code, response_json, transient).
        self.api._post_once = lambda *_: (False, None, None, True)
        self.assertFalse(self.api.send_telemetry(SAMPLE_PAYLOAD, db=self.db),
                         "send_telemetry() should fail while the signal is lost")

        pending = self.db.get_pending_queue()
        self.assertEqual(len(pending), 1, "exactly one payload should be queued")
        self.assertEqual(json.loads(pending[0]["payload"]), SAMPLE_PAYLOAD,
                         "the queued payload changed from the original")

        # 2) Signal back: flush_queue() must re-send the exact same payload.
        sent_payloads = []

        def fake_post_once(endpoint, body):
            sent_payloads.append(json.loads(body))
            return True, 200, {"success": True}, False

        self.api._post_once = fake_post_once
        self.api.online = True
        self.api.flush_queue(self.db)

        self.assertEqual(sent_payloads, [SAMPLE_PAYLOAD],
                         "flush_queue() must re-send the original payload exactly once")
        self.assertEqual(self.db.count_pending_queue(), 0, "the queue should be empty after a successful flush")


if __name__ == "__main__":
    unittest.main()
