"""End-to-end: Gateway -> Core -> Handler -> provider -> status back in Core.

Standard library only. Run through e2e/run.sh, which starts a fresh stack.
"""
import json
import os
import subprocess
import time
import unittest
import urllib.error
import urllib.request

GATEWAY = "http://127.0.0.1:19401"
CORE = "http://127.0.0.1:19402"
PROVIDER = "http://127.0.0.1:19500"
HANDLER = "http://127.0.0.1:19403"
TIMEOUT = 90


def call(url, payload=None):
    request = urllib.request.Request(
        url,
        data=None if payload is None else json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


def api(url, payload=None):
    status, body = call(url, payload)
    if status != 200:
        raise AssertionError(f"{url} returned {status}: {body}")
    return json.loads(body)["data"]


def wait_for(what, probe, timeout=TIMEOUT):
    deadline, last = time.time() + timeout, None
    while time.time() < deadline:
        try:
            result = probe()
            if result:
                return result
        except (OSError, AssertionError) as error:
            last = error
        time.sleep(1)
    raise AssertionError(f"timed out waiting for {what} (last error: {last})")


class SendNotificationTest(unittest.TestCase):
    events = {}

    @classmethod
    def setUpClass(cls):
        wait_for("core", lambda: call(CORE + "/apps")[0] == 200)
        api(CORE + "/dashboard/providers", {
            "unique_identifier": "fake_sms",
            "channel": "sms",
            "provider": "SMS_COUNTRY",
            "configuration": {
                "SMS_COUNTRY_URL": "http://fake-provider:9500/sms",
                "SMS_COUNTRY_USERNAME": "test",
                "SMS_COUNTRY_PASSWORD": "test",
                "SMS_COUNTRY_SENDER_ID": "test",
            },
        })
        api(CORE + "/dashboard/settings/default-priority",
            {"channel": "sms", "providers_priority": ["fake_sms"]})
        api(CORE + "/apps", {
            "name": "smoke_app",
            "metadata": {"sender_details": {"email": {
                "name": "Test", "address": "from@example.com",
                "reply_to": "reply@example.com"}}},
        })
        for priority in ("critical", "high", "medium", "low"):
            cls.events[priority] = api(CORE + "/event/create", {
                "app_name": "smoke_app",
                "event_name": f"smoke_{priority}",
                "priority": priority,
                "event_type": "transactional",
                "sms": {"content": "Order {{order_id}} shipped"},
            })["event_id"]
        # The Handler reads provider settings at startup, then every 5 minutes.
        cls.restart_handler()
        wait_for("handler", lambda: call(HANDLER + "/ping")[0] in (200, 404))
        time.sleep(5)

    @staticmethod
    def restart_handler():
        subprocess.run(["docker", "compose", "restart", "handler"], check=True,
                       cwd=os.path.dirname(os.path.abspath(__file__)), capture_output=True)

    def send(self, priority):
        payload = {
            "event_id": int(self.events[priority]),
            "source_identifier": f"e2e-{priority}",
            "to": {"mobile": ["9999999999"]},
            "body": {"order_id": f"A-{priority}"},
        }
        # Gateway refreshes its event cache every 10 seconds.
        return wait_for(f"gateway to accept {priority}",
                        lambda: api(GATEWAY + "/send-notification", payload))

    def assert_delivered(self, priority):
        request_id = self.send(priority)["request_id"]
        text = f"Order A-{priority} shipped"
        wait_for(f"provider to receive {priority}", lambda: any(
            m["message"] == text and m["mobilenumber"] == "9999999999"
            for m in json.loads(call(PROVIDER)[1])), timeout=45)

        def succeeded():
            rows = api(f"{CORE}/notifications/{request_id}")["notifications"]
            return [r for r in rows if r["channel"] == "sms" and r["status"] == "SUCCESS"]

        wait_for(f"{priority} status SUCCESS", succeeded, timeout=45)

    def test_high_priority(self):
        self.assert_delivered("high")

    def test_medium_priority(self):
        self.assert_delivered("medium")

    def test_low_priority(self):
        self.assert_delivered("low")

    def test_critical_priority(self):
        self.assert_delivered("critical")


if __name__ == "__main__":
    unittest.main(verbosity=2)
