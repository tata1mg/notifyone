"""Sample app, shared components and emails for the quick start. Each email is sent once to Mailpit.

Runs as the "samples" service of docker-compose.yml. It does nothing once the sample app exists,
so that edits and deletions are kept across restarts. Set SAMPLES=0 to start empty.
"""
import json
import os
import pathlib
import time
import urllib.error
import urllib.parse
import urllib.request

CORE = os.environ.get("CORE_URL", "http://core:9402")
GATEWAY = os.environ.get("GATEWAY_URL", "http://gateway:9401")
FOLDER = pathlib.Path(__file__).parent

APP, PROVIDER = "demo_shop", "demo_mailpit"
SENDER, RECIPIENT = "shop@example.com", "you@example.com"

COMPONENTS = {
    "brand_styles": "Fonts and colours",
    "brand_header": "Shop name and a heading",
    "price_summary": "Items, discount, delivery, tax and total",
    "brand_footer": "Support address",
}
ORDER = {"name": "Asha", "order_id": "A-1001", "discount": 50, "delivery_fee": 40, "tax_rate": 5,
         "line_items": [{"title": "Green tea", "qty": 2, "price": 180}, {"title": "Mug", "qty": 1, "price": 250}]}
REFUND = {"name": "Asha", "order_id": "A-1001", "refund_method": "card", "refund_days": 5,
          "line_items": [{"title": "Mug", "qty": 1, "price": 250}]}
EMAILS = {"order_confirmed": ("Order {{ order_id }} confirmed", ORDER),
          "refund_processed": ("Refund for order {{ order_id }}", REFUND)}


def call(url, payload=None, method=None):
    request = urllib.request.Request(url, data=None if payload is None else json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"}, method=method)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


def must(url, payload=None, method=None):
    status, body = call(url, payload, method)
    if status != 200:
        raise SystemExit(f"{url} returned {status}: {body}")
    return body["data"]


def add_provider():
    """Adds a provider for Mailpit. Returns whether email goes through it by default."""
    call(CORE + "/dashboard/providers", {
        "unique_identifier": PROVIDER, "channel": "email", "provider": "SMTP",
        "configuration": {"SMTP_HOST": "mailpit", "SMTP_PORT": "1025", "SMTP_SECURITY": "none"}})
    channels = must(CORE + "/dashboard/settings/default-priority/all")["channels"]
    priority = next((c["providers_priority"] for c in channels if c["code"] == "email"), [])
    return bool(priority) and priority[0]["unique_identifier"] == PROVIDER


def add_email(event, subject, data):
    content = (FOLDER / "emails" / f"{event}.mjml").read_text()
    call(CORE + "/event/create", {
        "app_name": APP, "event_name": event, "priority": "high", "event_type": "transactional",
        "email": {"subject": subject, "content": content, "description": "Sample"}})
    query = urllib.parse.urlencode({"channel": "email", "app_name": APP, "event_name": event})
    template = must(f"{CORE}/events?{query}")["email"][0]
    # Previewed and saved, as the dashboard does, so that it has the sample data to preview with.
    edit = {"id": template["id"], "subject": subject, "content": content, "data": data}
    must(CORE + "/email/template/preview", edit)
    must(CORE + "/email/template",
         {**edit, "app_name": APP, "event_name": event, "event_id": template["event_id"]}, method="PUT")
    return int(template["event_id"])


def check_provider():
    payload = {"unique_identifier": PROVIDER, "to": RECIPIENT, "sender_address": SENDER}
    for _ in range(60):  # The Handler may not be listening yet.
        status, body = call(CORE + "/dashboard/providers/email/test", payload)
        if status == 200:
            return
        time.sleep(1)
    raise SystemExit(f"the test email could not be sent: {body}")


def send(event_id, data):
    payload = {"event_id": event_id, "source_identifier": f"sample-{event_id}",
               "to": {"email": [RECIPIENT]}, "body": data}
    for _ in range(60):  # The Gateway reads new events every 10 seconds.
        try:
            status, body = call(GATEWAY + "/send-notification", payload)
        except OSError as error:  # Not listening yet.
            status, body = 0, error
        if status == 200:
            return
        time.sleep(1)
    raise SystemExit(f"the Gateway did not accept event {event_id}: {body}")


def main():
    if os.environ.get("SAMPLES", "1") == "0":
        return print("SAMPLES=0, nothing to load")
    if any(tenant["app_name"] == APP for tenant in must(CORE + "/apps")["tenants"]):
        return print("The samples are already loaded")

    for name, description in COMPONENTS.items():
        content = (FOLDER / "includes" / f"{name}.mjml").read_text()
        call(CORE + "/email/include/template", {"name": name, "content": content, "description": description})
    event_ids = {event: add_email(event, subject, data) for event, (subject, data) in EMAILS.items()}
    sends = add_provider()
    # Last, so that an interrupted load is finished on the next start.
    must(CORE + "/apps", {"name": APP, "metadata": {"sender_details": {"email": {
        "name": "Demo Shop", "address": SENDER, "reply_to": SENDER}}}})
    if not sends:
        return print("Loaded. Nothing sent, as email goes through another provider")

    # Also makes the Handler load the provider straight away.
    check_provider()
    for event, (_, data) in EMAILS.items():
        send(event_ids[event], data)
    print("Loaded and sent. See the emails in Mailpit, http://localhost:8025")


if __name__ == "__main__":
    main()
