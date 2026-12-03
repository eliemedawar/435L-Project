"""Circuit breakers for the Reports service's calls to its source services (Sprint II enhancement).
Developed by: Zoulfikar Shokor.

Reports builds every report from other services' GET /internal/stats. Without protection, a source that is
down or hanging makes every report request wait for the HTTP timeout, again and again. One breaker per
source service watches those calls:

    CLOSED     normal: calls go through. Each failure (unreachable, timeout or HTTP 5xx) is counted; a success
               resets the count. After FAILURE_THRESHOLD consecutive failures the breaker OPENS.
    OPEN       calls are NOT sent: the breaker answers at once with the fallback (below). After
               RECOVERY_TIMEOUT seconds it lets the next call through as a trial: HALF-OPEN.
    HALF-OPEN  exactly one trial call is in flight (other requests still get the fallback). Success -> CLOSED,
               failure -> OPEN again for another RECOVERY_TIMEOUT.

Fallback: the last successful answer from that source, if it is younger than FALLBACK_MAX_AGE seconds, is
returned and the report marks that source as stale (with its age). Without a recent answer the source is
unavailable: optional sources are listed in "unavailable_sources", required ones give 503 + Retry-After.

Each call's timeout is the shared HTTP_TIMEOUT setting (common.config, default 2 s).

Settings (environment / .env): CB_FAILURE_THRESHOLD (3), CB_RECOVERY_TIMEOUT (20 s), CB_FALLBACK_MAX_AGE (300 s).
State is kept in memory, per Reports process.
"""
import logging
import os
import threading
import time
from collections import deque

from common.db import iso, utcnow

CLOSED, OPEN, HALF_OPEN = "closed", "open", "half-open"
logger = logging.getLogger("sidrms.reports.circuit_breaker")


# Developed by: Zoulfikar Shokor
def _setting(name, default, kind=float, minimum=0):
    """Read a numeric setting; reject nonsense (e.g. a threshold of 0) instead of silently misbehaving."""
    raw = os.getenv(name)
    if raw in (None, ""):
        return default
    value = kind(raw)
    if value <= minimum:
        raise ValueError(f"{name} must be greater than {minimum}")
    return value


class CircuitBreaker:
    """Thread-safe breaker for one source service. `clock` is injectable so tests can move time forward."""

    # Developed by: Zoulfikar Shokor
    def __init__(self, name, failure_threshold=3, recovery_timeout=20.0, fallback_max_age=300.0, clock=time.monotonic):
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.fallback_max_age = fallback_max_age
        self._clock = clock
        self._lock = threading.Lock()
        self._state = CLOSED
        self._failures = 0
        self._opened_at = None
        self._trial_in_flight = False
        self._last_good = None             # (data, clock time, wall-clock ISO time) of the last success
        self.counters = {"calls": 0, "successes": 0, "failures": 0, "short_circuited": 0, "fallbacks": 0}
        self.transitions = deque(maxlen=20)

    # ---------- state machine ----------
    # Developed by: Zoulfikar Shokor
    def _move(self, new_state, reason):
        if new_state != self._state:
            self.transitions.append({"at": iso(utcnow()), "from": self._state, "to": new_state, "reason": reason})
            logger.warning("circuit breaker for %s: %s -> %s (%s)", self.name, self._state, new_state, reason)
            self._state = new_state

    # Developed by: Zoulfikar Shokor
    def _refresh(self):
        """OPEN becomes HALF-OPEN once the recovery timeout has passed (checked lazily, under the lock)."""
        if self._state == OPEN and self._clock() - self._opened_at >= self.recovery_timeout:
            self._move(HALF_OPEN, f"recovery timeout of {self.recovery_timeout:g} s elapsed")
            self._trial_in_flight = False

    @property
    def state(self):
        with self._lock:
            self._refresh()
            return self._state

    # Developed by: Zoulfikar Shokor
    def _allow(self):
        """Decide whether this call may reach the source. Returns True for a real call."""
        with self._lock:
            self._refresh()
            self.counters["calls"] += 1
            if self._state == CLOSED:
                return True
            if self._state == HALF_OPEN and not self._trial_in_flight:
                self._trial_in_flight = True          # this request is the single trial call
                return True
            self.counters["short_circuited"] += 1
            return False

    # Developed by: Zoulfikar Shokor
    def _on_success(self, data):
        with self._lock:
            self.counters["successes"] += 1
            self._failures = 0
            self._trial_in_flight = False
            self._last_good = (data, self._clock(), iso(utcnow()))
            if self._state != CLOSED:
                self._move(CLOSED, "trial call succeeded")

    # Developed by: Zoulfikar Shokor
    def _on_failure(self, reason):
        with self._lock:
            self.counters["failures"] += 1
            self._failures += 1
            self._trial_in_flight = False
            if self._state == HALF_OPEN:
                self._opened_at = self._clock()
                self._move(OPEN, f"trial call failed: {reason}")
            elif self._state == CLOSED and self._failures >= self.failure_threshold:
                self._opened_at = self._clock()
                self._move(OPEN, f"{self._failures} consecutive failures (last: {reason})")

    # ---------- public API ----------
    # Developed by: Zoulfikar Shokor
    def call(self, fetch):
        """fetch() -> (status_code, data) like common.clients.fetch_service (status None = not reachable).

        Returns a Result. A 4xx answer is not a failure of the source (it answered), so it does not trip the
        breaker, but it is not usable data either."""
        if not self._allow():
            return self._fallback("circuit open")
        try:
            status, data = fetch()
        except Exception:                      # never leave a half-open trial "in flight" forever
            status, data = None, None
        if status == 200:
            self._on_success(data)
            return Result(data=data, source="live", state=self.state)
        if status is None or status >= 500:
            self._on_failure("not reachable or timed out" if status is None else f"HTTP {status}")
            return self._fallback("call failed")
        return Result(data=None, source="error", state=self.state)

    # Developed by: Zoulfikar Shokor
    def _fallback(self, why):
        with self._lock:
            state = self._state
            if self._last_good is not None:
                data, at_clock, at_iso = self._last_good
                age = self._clock() - at_clock
                if age <= self.fallback_max_age:
                    self.counters["fallbacks"] += 1
                    return Result(data=data, source="fallback", state=state, as_of=at_iso, age_seconds=round(age, 1),
                                  reason=why)
            return Result(data=None, source="unavailable", state=state, reason=why, retry_after=self._retry_after())

    # Developed by: Zoulfikar Shokor
    def _retry_after(self):
        if self._state != OPEN:
            return None
        return max(1, int(round(self.recovery_timeout - (self._clock() - self._opened_at))))

    # Developed by: Zoulfikar Shokor
    def snapshot(self):
        """Operator view of this breaker (GET /reports/circuit-breakers)."""
        with self._lock:
            self._refresh()
            view = {"state": self._state, "consecutive_failures": self._failures,
                    "failure_threshold": self.failure_threshold, "counters": dict(self.counters),
                    "last_success_at": self._last_good[2] if self._last_good else None,
                    "transitions": list(self.transitions)}
            if self._state == OPEN:
                view["retry_in_seconds"] = self._retry_after()
            return view

    # Developed by: Zoulfikar Shokor
    def reset(self):
        with self._lock:
            self._failures, self._trial_in_flight = 0, False
            self._move(CLOSED, "manual reset by an administrator")


class Result:
    """What a guarded call produced. source: live | fallback | unavailable | error."""

    # Developed by: Zoulfikar Shokor
    def __init__(self, data, source, state, as_of=None, age_seconds=None, reason=None, retry_after=None):
        self.data, self.source, self.state = data, source, state
        self.as_of, self.age_seconds, self.reason, self.retry_after = as_of, age_seconds, reason, retry_after


class BreakerRegistry:
    """One breaker per source service, created on first use with the configured settings."""

    # Developed by: Zoulfikar Shokor
    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._lock = threading.Lock()
        self._breakers = {}
        self.configure()

    # Developed by: Zoulfikar Shokor
    def configure(self):
        """(Re)read the settings; existing breakers are replaced. Used at start-up and by tests."""
        self.failure_threshold = _setting("CB_FAILURE_THRESHOLD", 3, int)
        self.recovery_timeout = _setting("CB_RECOVERY_TIMEOUT", 20.0)
        self.fallback_max_age = _setting("CB_FALLBACK_MAX_AGE", 300.0, minimum=-1)
        with self._lock:
            self._breakers.clear()

    # Developed by: Zoulfikar Shokor
    def get(self, name):
        with self._lock:
            if name not in self._breakers:
                self._breakers[name] = CircuitBreaker(name, self.failure_threshold, self.recovery_timeout,
                                                      self.fallback_max_age, self._clock)
            return self._breakers[name]

    # Developed by: Zoulfikar Shokor
    def snapshot(self):
        with self._lock:
            names = sorted(self._breakers)
        return {"settings": {"failure_threshold": self.failure_threshold,
                             "recovery_timeout_seconds": self.recovery_timeout,
                             "fallback_max_age_seconds": self.fallback_max_age},
                "breakers": {name: self.get(name).snapshot() for name in names}}

    # Developed by: Zoulfikar Shokor
    def reset(self, name=None):
        """Close one named breaker (created if needed) or every existing one. Returns how many were reset."""
        if name is not None:
            self.get(name).reset()
            return 1
        with self._lock:
            breakers = list(self._breakers.values())
        for breaker in breakers:
            breaker.reset()
        return len(breakers)


BREAKERS = BreakerRegistry()
