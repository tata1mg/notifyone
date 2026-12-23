# Image for Gateway, Core and Handler in the Compose stack. Build context is the
# service's directory. Not for production: each service has its own Dockerfile.
FROM python:3.9-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends \
    git gcc curl build-essential libssl-dev libffi-dev python3-dev pkg-config
WORKDIR /app
COPY pyproject.toml uv.lock ./
ENV UV_PROJECT_ENVIRONMENT=/usr/local UV_PYTHON_DOWNLOADS=never
# The "ca" secret is empty unless CA_BUNDLE is set, for TLS-inspecting proxies.
RUN --mount=type=secret,id=ca \
    if [ -s /run/secrets/ca ]; then \
      export SSL_CERT_FILE=/run/secrets/ca PIP_CERT=/run/secrets/ca \
             REQUESTS_CA_BUNDLE=/run/secrets/ca GIT_SSL_CAINFO=/run/secrets/ca; \
    fi; \
    pip install uv==0.14.0 && uv sync --locked --no-dev --inexact
COPY . .
# Baked in, so that no host directory has to be shared with Docker.
ARG SERVICE
COPY --from=docker init_aws.py /docker/
COPY --from=docker config /config
RUN cp "/config/${SERVICE}.json" config.json
CMD ["python3", "-m", "app.service"]
