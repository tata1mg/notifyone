"""End-to-end: Gateway -> Core -> Handler -> provider -> status back in Core.

Standard library only. Run through e2e/run.sh, which starts a fresh stack.
"""
import json
import os
import subprocess
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request

GATEWAY = "http://127.0.0.1:19401"
CORE = "http://127.0.0.1:19402"
PROVIDER = "http://127.0.0.1:19500"
HANDLER = "http://127.0.0.1:19403"
MOTO = "http://127.0.0.1:19501"  # stands in for AWS SES
MAILPIT = "http://127.0.0.1:19425"  # receives what is sent over SMTP
TIMEOUT = 90

SENDER = "from@example.com"
RECIPIENT = "to@example.com"
SUBJECT = "Order {{ order_id }} for {{ name }}"
TEMPLATE = ("<html><body><h1>Hi {{ name }}</h1><ul>"
            "{% for item in line_items %}<li>{{ item.title }}: {{ item.price }}</li>{% endfor %}"
            "</ul></body></html>")
DATA = {"order_id": "A-1", "name": "Asha",
        "line_items": [{"title": "Tea", "price": 90}, {"title": "Cup", "price": 40}]}
RENDERED = "<html><body><h1>Hi Asha</h1><ul><li>Tea: 90</li><li>Cup: 40</li></ul></body></html>"

MJML = ('<mjml><mj-body><mj-section><mj-column><mj-text>Hi {{ name }}</mj-text>'
        '{% for item in line_items %}<mj-text>{{ item.title }}: {{ item.price }}</mj-text>{% endfor %}'
        '</mj-column></mj-section>{% include "smoke_footer" %}</mj-body></mjml>')
FOOTER = '<mj-section><mj-column><mj-text>Thanks from {{ name }}\'s shop</mj-text></mj-column></mj-section>'


def call(url, payload=None, method=None):
    request = urllib.request.Request(
        url,
        data=None if payload is None else json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


def api(url, payload=None, method=None):
    status, body = call(url, payload, method)
    if status != 200:
        raise AssertionError(f"{url} returned {status}: {body}")
    return json.loads(body)["data"]


def verify_sender():
    """SES only sends from addresses it has verified."""
    request = urllib.request.Request(
        MOTO,
        data=urllib.parse.urlencode({"Action": "VerifyEmailIdentity", "EmailAddress": SENDER}).encode(),
        headers={"Authorization": "AWS4-HMAC-SHA256 Credential=test/20260101/eu-west-2/ses/aws4_request, "
                                  "SignedHeaders=host, Signature=test"},
    )
    urllib.request.urlopen(request, timeout=15).close()


def sent_emails():
    return json.loads(call(MOTO + "/moto-api/data.json")[1]).get("ses", {}).get("Message", [])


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


SLACK_TEMPLATE = json.dumps({
    "text": "Order {{ order_id }}",
    "blocks": [{"type": "section", "text": {"type": "mrkdwn", "text": "*{{ name }}* placed order {{ order_id }}"}}],
})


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
        verify_sender()
        api(CORE + "/dashboard/providers", {
            "unique_identifier": "fake_email",
            "channel": "email",
            "provider": "AWS_SES",
            "configuration": {"AWS_REGION": "eu-west-2"},
        })
        api(CORE + "/dashboard/settings/default-priority",
            {"channel": "email", "providers_priority": ["fake_email"]})
        cls.events["email"] = api(CORE + "/event/create", {
            "app_name": "smoke_app",
            "event_name": "smoke_email",
            "priority": "high",
            "event_type": "transactional",
            "email": {"subject": SUBJECT, "content": TEMPLATE, "description": "smoke"},
        })["event_id"]
        # Created here, as Core caches the event list the Gateway reads for 5 minutes.
        cls.footer_id = api(CORE + "/email/include/template",
                            {"name": "smoke_footer", "content": FOOTER})["id"]
        cls.events["mjml"] = api(CORE + "/event/create", {
            "app_name": "smoke_app",
            "event_name": "smoke_mjml",
            "priority": "high",
            "event_type": "transactional",
            "email": {"subject": SUBJECT, "content": MJML, "description": "smoke"},
        })["event_id"]
        api(CORE + "/dashboard/providers", {
            "unique_identifier": "fake_slack",
            "channel": "slack",
            "provider": "SLACK",
            "configuration": {"SLACK_BOT_TOKEN": "xoxb-test"},
        })
        api(CORE + "/dashboard/settings/default-priority",
            {"channel": "slack", "providers_priority": ["fake_slack"]})
        for priority in ("critical", "high"):
            cls.events[f"slack_{priority}"] = api(CORE + "/event/create", {
                "app_name": "smoke_app",
                "event_name": f"smoke_slack_{priority}",
                "priority": priority,
                "event_type": "transactional",
                "slack": {"content": SLACK_TEMPLATE},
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

    def send_email(self, source_identifier, event_id=None):
        payload = {
            "event_id": int(event_id or self.events["email"]),
            "source_identifier": source_identifier,
            "to": {"email": [RECIPIENT]},
            "body": DATA,
        }
        return wait_for("gateway to accept the email",
                        lambda: api(GATEWAY + "/send-notification", payload))["request_id"]

    def assert_email_delivered(self, source_identifier, subject, body, event_id=None):
        """The email that reaches SES, and the status Core records for it."""
        request_id = self.send_email(source_identifier, event_id)

        def delivered():
            return [m for m in sent_emails() if m["body"] == body]

        def rows():
            return [r for r in api(f"{CORE}/notifications/{request_id}")["notifications"]
                    if r["channel"] == "email"]

        try:
            message = wait_for("SES to receive the email", delivered, timeout=45)[0]
        except AssertionError:
            raise AssertionError(f"not sent as expected.\nSES has: {sent_emails()}\nCore has: {rows()}")
        self.assertEqual(message["subject"], subject)
        self.assertEqual(message["destinations"]["ToAddresses"], [RECIPIENT])
        self.assertIn(SENDER, message["source"])
        wait_for("email status SUCCESS",
                 lambda: [r for r in rows() if r["status"] == "SUCCESS"], timeout=45)

    def test_email(self):
        """What the dashboard previews is what gets delivered, before and after an edit."""
        template = api(f"{CORE}/events?channel=email&event_name=smoke_email")["email"][0]

        def preview(content):
            return api(CORE + "/email/template/preview", {
                "id": template["id"], "subject": SUBJECT, "content": content, "data": DATA,
            })["previews"]

        shown = preview(TEMPLATE)
        self.assertEqual(shown, {"subject": "Order A-1 for Asha", "content": RENDERED})
        self.assert_email_delivered("e2e-email-1", shown["subject"], shown["content"])

        # Save an edit the way the dashboard does: preview it, then update.
        edited = TEMPLATE.replace("Hi {{ name }}", "Hello {{ name }}")
        shown = preview(edited)
        self.assertEqual(shown["content"], RENDERED.replace("Hi Asha", "Hello Asha"))
        api(CORE + "/email/template", {
            "id": template["id"], "subject": SUBJECT, "content": edited, "data": DATA,
            "app_name": "smoke_app", "event_name": "smoke_email", "event_id": template["event_id"],
        }, method="PUT")
        self.assert_email_delivered("e2e-email-2", shown["subject"], shown["content"])

    def test_mjml(self):
        """An MJML email with a shared footer is delivered as previewed, also after the footer changes."""
        footer_id, event_id = self.footer_id, self.events["mjml"]
        template = api(f"{CORE}/events?channel=email&event_name=smoke_mjml")["email"][0]
        self.assertEqual(template["includes"], [{"id": footer_id, "name": "smoke_footer"}])

        def preview(template_id, content):
            return api(CORE + "/email/template/preview", {
                "id": template_id, "subject": SUBJECT, "content": content, "data": DATA,
            })["previews"]

        shown = preview(template["id"], MJML)
        for text in ("<!doctype html>", "Hi Asha", "Cup: 40", "Thanks from Asha"):
            self.assertIn(text, shown["content"])
        self.assertNotIn("<mj-", shown["content"])
        self.assert_email_delivered("e2e-mjml-1", shown["subject"], shown["content"],
                                    event_id=event_id)

        # Editing the footer previews every email that includes it.
        edited = FOOTER.replace("Thanks from", "Regards from")
        shown = preview(footer_id, edited)
        self.assertEqual(len(shown), 1)
        self.assertIn("Regards from Asha", shown[0]["content"])
        api(CORE + "/email/template", {
            "id": footer_id, "subject": SUBJECT, "content": edited, "data": DATA,
        }, method="PUT")
        self.assert_email_delivered("e2e-mjml-2", shown[0]["subject"], shown[0]["content"],
                                    event_id=event_id)

        status, body = call(CORE + "/email/template/preview", {
            "id": template["id"], "subject": SUBJECT, "data": DATA,
            "content": '<mjml><mj-body>{% include "nope" %}</mj-body></mjml>'})
        self.assertEqual(status, 400, body)
        self.assertIn('no include named', body)

    def test_samples(self):
        """The quick start's samples load, arrive, and load only once."""
        api(CORE + "/dashboard/providers", {
            "unique_identifier": "demo_mailpit", "channel": "email", "provider": "SMTP",
            "configuration": {"SMTP_HOST": "mailpit", "SMTP_PORT": "1025", "SMTP_SECURITY": "none"}})
        api(CORE + "/dashboard/settings/default-priority",
            {"channel": "email", "providers_priority": ["demo_mailpit"]})

        def load():
            run = subprocess.run(["docker", "compose", "run", "--rm", "--no-deps", "-T", "samples"],
                                 cwd=os.path.dirname(os.path.abspath(__file__)), capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            return run.stdout

        self.assertIn("Loaded and sent", load())

        def subjects():
            return {m["Subject"] for m in json.loads(call(MAILPIT + "/api/v1/messages")[1])["messages"]}

        wait_for("the sample emails", lambda: {
            "Order A-1001 confirmed", "Refund for order A-1001"} <= subjects(), timeout=45)
        self.assertIn("already loaded", load())

        components = {c["name"]: c for c in api(CORE + "/email/include/template")["components"]}
        header = components["brand_header"]
        self.assertEqual(sorted(e["event_name"] for e in header["used_by"]),
                         ["order_confirmed", "refund_processed"])
        status, body = call(f"{CORE}/email/include/template/{header['id']}", method="DELETE")
        self.assertEqual(status, 400, body)

    def test_smtp(self):
        """A new SMTP provider can be checked and used without restarting anything."""
        api(CORE + "/dashboard/providers", {
            "unique_identifier": "mail_catcher",
            "channel": "email",
            "provider": "SMTP",
            "configuration": {"SMTP_HOST": "mailpit", "SMTP_PORT": "1025", "SMTP_SECURITY": "none"},
        })

        def inbox(subject):
            messages = json.loads(call(MAILPIT + "/api/v1/messages")[1])["messages"]
            return [m for m in messages if m["Subject"] == subject]

        def send_test_email():
            api(CORE + "/dashboard/providers/email/test", {
                "unique_identifier": "mail_catcher", "to": RECIPIENT, "sender_address": SENDER})

        api(CORE + "/dashboard/settings/default-priority",
            {"channel": "email", "providers_priority": ["mail_catcher"]})
        # Also makes the Handler load the new priority straight away.
        send_test_email()
        wait_for("the test email", lambda: inbox("NotifyOne test email"), timeout=15)

        request_id = self.send_email("e2e-smtp")
        message = wait_for("the email over SMTP", lambda: inbox("Order A-1 for Asha"), timeout=45)[0]
        self.assertEqual([to["Address"] for to in message["To"]], [RECIPIENT])
        self.assertEqual(message["From"]["Address"], SENDER)
        html = json.loads(call(f"{MAILPIT}/api/v1/message/{message['ID']}")[1])["HTML"]
        # test_email may have run first and edited the greeting.
        self.assertEqual(html.strip().replace("Hello Asha", "Hi Asha"), RENDERED)
        wait_for("email status SUCCESS", lambda: [
            r for r in api(f"{CORE}/notifications/{request_id}")["notifications"]
            if r["channel"] == "email" and r["status"] == "SUCCESS"], timeout=45)

    def test_slack(self):
        """A Slack event reaches the channel named in the request, on the queued and the direct path."""
        api(CORE + "/dashboard/providers/slack/test", {"unique_identifier": "fake_slack", "to": "#ops"})
        status, body = call(CORE + "/dashboard/providers/slack/test",
                            {"unique_identifier": "fake_slack", "to": "#missing"})
        self.assertEqual(status, 400, body)
        self.assertIn("no such channel", body)

        # A quote in the data must not break the JSON of the template.
        data = {"order_id": "S-1", "name": 'Asha "A"'}
        preview = api(CORE + "/slack/template/preview", {"content": SLACK_TEMPLATE, "data": data})
        self.assertEqual(json.loads(preview)["blocks"][0]["text"]["text"], '*Asha "A"* placed order S-1')

        for priority in ("high", "critical"):
            payload = {
                "event_id": int(self.events[f"slack_{priority}"]),
                "source_identifier": f"e2e-slack-{priority}",
                "to": {"slack": [f"#{priority}"]},
                "body": data,
            }
            request_id = wait_for("gateway to accept the Slack message",
                                  lambda: api(GATEWAY + "/send-notification", payload))["request_id"]
            message = wait_for(f"Slack to receive {priority}", lambda: [
                m for m in json.loads(call(PROVIDER + "/slack")[1]) if m["channel"] == f"#{priority}"],
                timeout=45)[0]
            self.assertEqual(message["blocks"][0]["text"]["text"], '*Asha "A"* placed order S-1')
            wait_for("Slack status SUCCESS", lambda: [
                r for r in api(f"{CORE}/notifications/{request_id}")["notifications"]
                if r["channel"] == "slack" and r["status"] == "SUCCESS"], timeout=45)

    def test_new_event(self):
        """An event created while everything is running can be sent within seconds."""
        self.events["new"] = api(CORE + "/event/create", {
            "app_name": "smoke_app",
            "event_name": "smoke_new",
            "priority": "high",
            "event_type": "transactional",
            "sms": {"content": "Order {{order_id}} shipped"},
        })["event_id"]
        started = time.time()
        self.assert_delivered("new")
        self.assertLess(time.time() - started, 60)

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
