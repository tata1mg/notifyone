# End-to-end send test

Runs the quick start stack from the root `docker-compose.yml` without the
dashboard, adds a fake SMS provider and Slack, a fake AWS SES and a Mailpit mail server, and sends one SMS per priority, a few
emails and two Slack messages through them.
Nothing leaves your machine except image and package downloads.

```bash
./e2e/run.sh
```

Needs Docker and Python 3.8+. The submodules must be checked out.

- `KEEP=1 ./e2e/run.sh` leaves the stack up. Stop it with
  `docker compose -p notifyone-e2e down -v`.
- Behind a TLS-inspecting proxy, set `CA_BUNDLE` to a PEM file holding its
  root certificate.

## What it checks
- SMS: the provider receives the rendered text, and Core records the send as `SUCCESS`.
- Email: the preview renders the template, the same subject and body reach SES, and Core records `SUCCESS`.
  This is repeated after the template is edited and saved. How the email looks in a mail client is not checked.
- MJML: an email with a shared include is delivered as previewed, also after the include is edited.
- Samples: the quick start's sample emails load and arrive, and a component in use cannot be deleted.
- Slack: a test message, a refused one, and an event's blocks with the data filled in, on a queued and a critical priority.
- SMTP: a new provider can send a test email at once, and an event's email then arrives over SMTP.

## Not covered yet
- Push and WhatsApp.
- Email with attachments, CC or BCC, and providers other than AWS SES and SMTP without TLS or login.
- Provider failover and priority rules.
- The dashboard.
- The services' own `Dockerfile`s. The stack builds with `docker/python.Dockerfile`.
