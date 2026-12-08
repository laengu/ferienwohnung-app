# v3.15.0: public-source preparation based on v3.14.4; Debian 13 (Trixie).
# Always rebuild with --pull --no-cache to receive the current base image.
FROM python:3.13.18-slim-trixie

LABEL org.opencontainers.image.title="Ferienwohnung" \
      org.opencontainers.image.version="3.15.0" \
      org.opencontainers.image.description="Configurable self-hosted holiday apartment booking calendar"

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    GUNICORN_CMD_ARGS="--no-control-socket"

# Install currently available Debian security updates (including zlib fixes).
# The package index is discarded to keep the image small.
RUN set -eux; \
    apt-get update; \
    apt-get upgrade -y --no-install-recommends; \
    apt-get install -y --no-install-recommends tzdata; \
    rm -rf /var/lib/apt/lists/*; \
    python -m pip install --no-cache-dir --upgrade 'pip==26.3'

COPY requirements.txt ./
RUN set -eux; \
    python -m pip install --no-cache-dir -r requirements.txt; \
    python -m pip install --no-cache-dir --upgrade "setuptools==84.2.1"; \
    python -m pip check; \
    python -c "from importlib.metadata import version; assert version('setuptools') == '84.2.1', version('setuptools'); print('Setuptools security version OK')"; \
    python -c "import flask, flask_limiter, psycopg, psycopg_pool, pyotp, qrcode, argon2, cryptography, pywebpush, gunicorn; from zoneinfo import ZoneInfo; ZoneInfo('Europe/Zurich'); print('Dependencies and Swiss timezone work')"; \
    useradd -r -u 10001 app

COPY . .

# Test app import and a small set of routes without contacting PostgreSQL.
# The temporary secret exists only for this build command, not in the image ENV.
RUN SESSION_SECRET=build-test-only-not-for-production-0000000000000000 \
    python -m unittest discover -s tests -v

USER app
EXPOSE 3000
CMD ["sh", "-c", "python /app/wait_for_db.py && python /app/startup.py && exec gunicorn -c gunicorn.conf.py app:app"]
