# Test image for any NotifyOne service. Build context is the service's directory.
# Dependencies come from its uv.lock, or its Pipfile.lock if it has none.
FROM python:3.9-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends \
    git gcc curl build-essential libssl-dev libffi-dev python3-dev pkg-config
# cryptography has no wheel for every platform in the lock files and needs Rust.
ENV RUSTUP_HOME=/usr/local/rustup CARGO_HOME=/usr/local/cargo PATH=/usr/local/cargo/bin:$PATH
COPY --from=rust:1-slim-bookworm /usr/local/rustup /usr/local/rustup
COPY --from=rust:1-slim-bookworm /usr/local/cargo /usr/local/cargo
WORKDIR /app
# Globs, so that either set of files may be absent.
COPY pyproject.tom[l] uv.loc[k] Pipfil[e] Pipfile.loc[k] ./
ENV UV_PROJECT_ENVIRONMENT=/usr/local UV_PYTHON_DOWNLOADS=never
# The "ca" secret is optional: set E2E_CA_BUNDLE behind a TLS-inspecting proxy.
RUN --mount=type=secret,id=ca \
    if [ -s /run/secrets/ca ]; then \
      export SSL_CERT_FILE=/run/secrets/ca PIP_CERT=/run/secrets/ca \
             REQUESTS_CA_BUNDLE=/run/secrets/ca GIT_SSL_CAINFO=/run/secrets/ca; \
    fi; \
    if [ -f uv.lock ]; then \
      pip install uv==0.14.0 && uv sync --locked --no-dev --inexact; \
    else \
      pip install pipenv==2023.12.1 && pipenv sync --system; \
    fi
COPY . .
# Test-only files, baked in so that no host directory has to be shared with Docker.
ARG SERVICE
COPY --from=e2e init_aws.py fake_provider.py /e2e/
COPY --from=e2e config /e2e/config
RUN cp "/e2e/config/${SERVICE}.json" config.json
CMD ["python3", "-m", "app.service"]
