"""Central configuration, loaded from the .env file at the repository root."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")
if not os.getenv("DATABASE_URL"):
    # Local default database: SQLite cannot create its file in a missing folder. (Containers set
    # DATABASE_URL to the /data volume and run as an unprivileged user, so they skip this.)
    (ROOT_DIR / "database").mkdir(exist_ok=True)

# Port of every service. Other services find each other through these.
SERVICE_PORTS = {
    "users": 5001,
    "assets": 5002,
    "incidents": 5003,
    "threats": 5004,
    "logs": 5005,
    "reports": 5006,
    "vulnerabilities": 5007,
    "notifications": 5008,
    "playbooks": 5009,
}


def _required(name):
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing {name} in .env (copy .env.example to .env and fill it in)")
    return value


class Config:
    JWT_SECRET = _required("JWT_SECRET")
    SERVICE_KEY = _required("SERVICE_KEY")
    JWT_ALGORITHM = "HS256"
    JWT_EXPIRES_MIN = int(os.getenv("JWT_EXPIRES_MIN", "60"))

    # One shared database for all services. The SQLite path is absolute so every
    # service process points to the same file no matter where it is started from.
    DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{(ROOT_DIR / 'database' / 'sidrms.db').as_posix()}"

    DEBUG = os.getenv("FLASK_DEBUG", "0") == "1"
    HOST = os.getenv("HOST", "127.0.0.1")                      # 0.0.0.0 inside containers
    FAULT_INJECTION = os.getenv("FAULT_INJECTION", "0") == "1"  # Sprint II 500 demo only, off by default
    HTTP_TIMEOUT = float(os.getenv("HTTP_TIMEOUT", "2"))
    # Sprint II MFA: deleting users and changing roles/status need an admin signed in with a TOTP code.
    MFA_ENFORCE_ADMIN = os.getenv("MFA_ENFORCE_ADMIN", "1") == "1"
    MFA_ISSUER = os.getenv("MFA_ISSUER", "SIDRMS")


def service_url(service_name):
    """Base URL of a service, e.g. service_url('logs') -> 'http://127.0.0.1:5005'.
    Can be overridden in .env with LOGS_URL=..., USERS_URL=..., etc."""
    override = os.getenv(f"{service_name.upper()}_URL")
    if override:
        return override.rstrip("/")
    return f"http://127.0.0.1:{SERVICE_PORTS[service_name]}"
