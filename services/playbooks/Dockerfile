# Incident Response Playbooks Service image. Developed by: Zoulfikar Shokor.
# Build from the repository root:  docker build -f services/playbooks/Dockerfile -t sidrms-playbooks:2.0 .
# No secrets are baked in: JWT_SECRET and SERVICE_KEY are passed at run time (.env / env_file).
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    DATABASE_URL=sqlite:////data/sidrms.db

WORKDIR /app

# Dependencies first, so this layer is cached when only the code changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Shared code + this service only (tests, profiling and build files are excluded by .dockerignore).
COPY common/ common/
COPY models/ models/
COPY services/__init__.py services/
# Playbooks upgrades older databases at start-up (execution_history column), so it needs the migration module.
COPY database/migrate.py database/
COPY services/playbooks/ services/playbooks/

# Run as an unprivileged user; /data is the persistent volume for the SQLite database.
RUN useradd --create-home --uid 10001 appuser && mkdir -p /data && chown appuser /data
USER appuser
VOLUME ["/data"]

EXPOSE 5009
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:5009/health', timeout=2).status == 200 else 1)"

CMD ["python", "-m", "services.playbooks.app"]
