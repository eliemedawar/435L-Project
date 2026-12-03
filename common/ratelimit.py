"""Rate limiting and throttling (Sprint II enhancement). Owner: Elie Medawar.

A sliding-window limiter: a key (for example client IP + username) may make at most `limit` requests
in any `window` seconds. Extra requests get HTTP 429 Too Many Requests with a Retry-After header and are
audit-logged as RATE_LIMITED. Limits are configurable per endpoint through environment variables:

    RATE_LIMIT_LOGIN=5/60          5 login attempts per minute per client + account
    RATE_LIMIT_REGISTER=10/3600    10 registrations per hour per client
    RATE_LIMIT_ENABLED=0           switch every limit off (e.g. for load tests)

    @users_bp.route("/users/login", methods=["POST"])
    @rate_limit("login", default="5/60", key=lambda: f"{client_ip()}|{login_identifier()}")
    def login(): ...

Limitation: counters live in the memory of one process. Several instances behind a load balancer would
each count separately; a shared store such as Redis would be needed then.
"""
import os
import threading
import time
from collections import deque
from functools import wraps

from flask import current_app, request

from common.errors import APIError

_lock = threading.Lock()
_hits = {}          # (name, key) -> deque of request timestamps inside the window


class TooManyRequests(APIError):
    status_code = 429

    def __init__(self, message, retry_after):
        super().__init__(message)
        self.retry_after = retry_after


def parse_limit(text):
    """'5/60' -> (5, 60.0): 5 requests per 60 seconds."""
    count, seconds = text.split("/")
    count, seconds = int(count), float(seconds)
    if count < 1 or seconds <= 0:
        raise ValueError(f"Invalid rate limit '{text}'")
    return count, seconds


def configured_limit(name, default):
    return parse_limit(os.getenv(f"RATE_LIMIT_{name.upper()}", default))


def client_ip():
    # Behind our own trusted proxy only; otherwise X-Forwarded-For could be forged to dodge the limit.
    return request.remote_addr or "unknown"


def check(name, key, limit, window, now=None):
    """Record one request. Returns seconds to wait (0 when allowed)."""
    now = time.monotonic() if now is None else now
    with _lock:
        hits = _hits.setdefault((name, key), deque())
        while hits and hits[0] <= now - window:
            hits.popleft()
        if len(hits) >= limit:
            return max(1, int(hits[0] + window - now + 0.999))
        hits.append(now)
        return 0


def reset():
    """Forget every counter (tests and demonstrations)."""
    with _lock:
        _hits.clear()


def rate_limit(name, default, key):
    """Decorator: at most `default` (or RATE_LIMIT_<NAME>) requests per window for each key()."""
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if os.getenv("RATE_LIMIT_ENABLED", "1") == "1":
                limit, window = configured_limit(name, default)
                wait = check(name, key(), limit, window)
                if wait:
                    from common.clients import log_event
                    log_event(None, "RATE_LIMITED", f"Too many {name} requests from {client_ip()} "
                              f"(limit {limit} per {window:g}s)", severity="Warning",
                              service=current_app.config.get("SERVICE_NAME"))
                    raise TooManyRequests(f"Too many {name} attempts. Try again in {wait} seconds", wait)
            return view(*args, **kwargs)
        return wrapper
    return decorator
