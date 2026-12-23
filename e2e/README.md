# End-to-end send test

Builds Gateway, Core and Handler from the local submodules, then sends one SMS
per priority through them to a fake provider. Nothing leaves your machine
except image and package downloads.

```bash
./e2e/run.sh
```

Needs Docker and Python 3.8+. The submodules must be checked out.

- `KEEP=1 ./e2e/run.sh` leaves the stack up. Stop it with
  `docker compose -f e2e/docker-compose.yml down -v`.
- Behind a TLS-inspecting proxy, set `E2E_CA_BUNDLE` to a PEM file holding its
  root certificate.

## What it checks
The provider receives the rendered text, and Core records the send as `SUCCESS`.

## Not covered yet
- Email, push and WhatsApp.
- Provider failover and priority rules.
- The services' own `Dockerfile`s. The test image uses a newer Python 3.9 base.
