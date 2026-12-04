"""Tests for the Reports circuit breakers: state machine, fallback, settings and HTTP behaviour.
Developed by: Zoulfikar Shokor.

A fake clock replaces time.monotonic, so "wait 20 seconds" is instant and deterministic."""
import pytest

from common.testing import auth_header
from services.reports.circuit_breaker import BREAKERS, CLOSED, HALF_OPEN, OPEN, BreakerRegistry, CircuitBreaker
from services.reports.tests.conftest import STATS, down

STATS_OK = (200, {"total_assets": 30})
DOWN = (None, None)


class FakeClock:
    # Developed by: Zoulfikar Shokor
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


class Source:
    """A scripted source service: answers from a list and counts the calls that really reach it."""

    # Developed by: Zoulfikar Shokor
    def __init__(self, *answers):
        self.answers, self.calls = list(answers), 0

    def __call__(self):
        self.calls += 1
        return self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]


# Developed by: Zoulfikar Shokor
@pytest.fixture
def clock():
    return FakeClock()


# Developed by: Zoulfikar Shokor
@pytest.fixture
def breaker(clock):
    return CircuitBreaker("assets", failure_threshold=3, recovery_timeout=20, fallback_max_age=300, clock=clock)


# Developed by: Zoulfikar Shokor
def trip(breaker):
    for _ in range(breaker.failure_threshold):
        breaker.call(Source(DOWN))
    assert breaker.state == OPEN


class TestClosedState:
    def test_starts_closed_and_passes_calls(self, breaker):
        result = breaker.call(Source(STATS_OK))
        assert breaker.state == CLOSED and result.source == "live" and result.data == {"total_assets": 30}

    def test_failures_below_threshold_stay_closed(self, breaker):
        for _ in range(2):
            assert breaker.call(Source(DOWN)).source == "unavailable"
        assert breaker.state == CLOSED and breaker.snapshot()["consecutive_failures"] == 2

    def test_threshold_opens(self, breaker):
        trip(breaker)
        assert breaker.snapshot()["transitions"][-1]["reason"].startswith("3 consecutive failures")

    def test_success_resets_the_count(self, breaker):
        breaker.call(Source(DOWN))
        breaker.call(Source(DOWN))
        breaker.call(Source(STATS_OK))
        breaker.call(Source(DOWN))
        assert breaker.state == CLOSED and breaker.snapshot()["consecutive_failures"] == 1

    @pytest.mark.parametrize("answer", [(500, None), (503, None), (None, None)])
    def test_server_errors_and_timeouts_count(self, breaker, answer):
        for _ in range(3):
            breaker.call(Source(answer))
        assert breaker.state == OPEN

    @pytest.mark.parametrize("answer", [(401, None), (404, None)])
    def test_client_errors_do_not_trip(self, breaker, answer):
        for _ in range(5):
            assert breaker.call(Source(answer)).source == "error"
        assert breaker.state == CLOSED

    def test_exception_counts_as_failure(self, breaker):
        def explode():
            raise RuntimeError("boom")
        for _ in range(3):
            breaker.call(explode)
        assert breaker.state == OPEN


class TestOpenAndHalfOpen:
    def test_open_does_not_call_the_source(self, breaker):
        trip(breaker)
        source = Source(STATS_OK)
        result = breaker.call(source)
        assert source.calls == 0 and result.source == "unavailable" and result.reason == "circuit open"
        assert breaker.snapshot()["counters"]["short_circuited"] == 1

    def test_retry_after_counts_down(self, breaker, clock):
        trip(breaker)
        assert breaker.call(Source(STATS_OK)).retry_after == 20
        clock.advance(15)
        assert breaker.call(Source(STATS_OK)).retry_after == 5

    def test_half_open_after_recovery_timeout(self, breaker, clock):
        trip(breaker)
        clock.advance(19.9)
        assert breaker.state == OPEN
        clock.advance(0.1)
        assert breaker.state == HALF_OPEN

    def test_successful_trial_closes(self, breaker, clock):
        trip(breaker)
        clock.advance(20)
        source = Source(STATS_OK)
        assert breaker.call(source).source == "live" and source.calls == 1
        assert breaker.state == CLOSED
        assert [t["to"] for t in breaker.snapshot()["transitions"]] == [OPEN, HALF_OPEN, CLOSED]

    def test_failed_trial_reopens_for_a_full_timeout(self, breaker, clock):
        trip(breaker)
        clock.advance(20)
        breaker.call(Source(DOWN))
        assert breaker.state == OPEN
        clock.advance(19)
        assert breaker.state == OPEN                   # the timeout restarted at the failed trial

    def test_only_one_trial_at_a_time(self, breaker, clock):
        trip(breaker)
        clock.advance(20)
        seen = []

        def slow_trial():
            # While the trial is in flight, a second request must not reach the source.
            other = Source(STATS_OK)
            seen.append(breaker.call(other).source)
            seen.append(other.calls)
            return STATS_OK

        breaker.call(slow_trial)
        assert seen == ["unavailable", 0] and breaker.state == CLOSED

    def test_manual_reset(self, breaker):
        trip(breaker)
        breaker.reset()
        assert breaker.state == CLOSED and breaker.call(Source(STATS_OK)).source == "live"


class TestFallback:
    def test_last_good_answer_is_served_while_open(self, breaker, clock):
        breaker.call(Source(STATS_OK))
        clock.advance(30)
        trip(breaker)
        result = breaker.call(Source(STATS_OK))
        assert result.source == "fallback" and result.data == {"total_assets": 30}
        assert result.age_seconds == 30 and result.as_of is not None

    def test_failed_call_also_falls_back(self, breaker):
        breaker.call(Source(STATS_OK))
        assert breaker.call(Source(DOWN)).source == "fallback"

    def test_too_old_fallback_is_not_used(self, breaker, clock):
        breaker.call(Source(STATS_OK))
        clock.advance(301)
        assert breaker.call(Source(DOWN)).source == "unavailable"


class TestSettings:
    def test_defaults(self, monkeypatch):
        registry = BreakerRegistry()
        assert (registry.failure_threshold, registry.recovery_timeout, registry.fallback_max_age) == (3, 20.0, 300.0)

    def test_from_environment(self, monkeypatch):
        monkeypatch.setenv("CB_FAILURE_THRESHOLD", "5")
        monkeypatch.setenv("CB_RECOVERY_TIMEOUT", "7.5")
        monkeypatch.setenv("CB_FALLBACK_MAX_AGE", "0")         # 0 = never serve stale data
        registry = BreakerRegistry()
        assert registry.get("logs").failure_threshold == 5 and registry.get("logs").recovery_timeout == 7.5
        assert registry.fallback_max_age == 0

    @pytest.mark.parametrize("name,value", [("CB_FAILURE_THRESHOLD", "0"), ("CB_RECOVERY_TIMEOUT", "-1"),
                                            ("CB_FAILURE_THRESHOLD", "three")])
    def test_invalid_settings_are_rejected(self, monkeypatch, name, value):
        monkeypatch.setenv(name, value)
        with pytest.raises(ValueError):
            BreakerRegistry()


# ---------------------------------------------------------------- through the HTTP API
# Developed by: Zoulfikar Shokor
def get(client, path, role="auditor"):
    return client.get(path, headers=auth_header(role, 7, f"{role}7"))


# Developed by: Zoulfikar Shokor
@pytest.fixture
def fake_time(monkeypatch, clock):
    monkeypatch.setattr(BREAKERS, "_clock", clock)
    BREAKERS.configure()
    return clock


class TestThroughTheApi:
    def test_required_source_trips_then_short_circuits_with_retry_after(self, client, sources, fake_time):
        down(sources, "assets")
        for _ in range(3):
            assert get(client, "/reports/assets").status_code == 503
        response = get(client, "/reports/assets")
        assert response.status_code == 503 and response.headers["Retry-After"] == "20"
        assert response.get_json()["message"] == ("Cannot generate the asset report: the assets service is "
                                                  "unavailable (circuit open, next retry in 20 s)")

    def test_recovery_after_restart(self, client, sources, fake_time):
        saved = sources.pop(("assets", "/internal/stats"))
        for _ in range(3):
            get(client, "/reports/assets")
        sources[("assets", "/internal/stats")] = saved             # the service comes back
        assert get(client, "/reports/assets").status_code == 503    # still open: not even tried
        fake_time.advance(20)
        assert get(client, "/reports/assets").status_code == 200    # half-open trial succeeds
        assert BREAKERS.get("assets").state == CLOSED

    def test_stale_fallback_is_labelled(self, client, sources, fake_time):
        assert get(client, "/reports/assets").status_code == 200    # remembered as the last good answer
        fake_time.advance(42)
        down(sources, "assets")
        response = get(client, "/reports/assets")
        data = response.get_json()["data"]
        assert response.status_code == 200 and data["total_assets"] == STATS["assets"]["total_assets"]
        assert data["stale_sources"]["assets"]["age_seconds"] == 42
        assert data["stale_sources"]["assets"]["circuit"] == CLOSED

    def test_summary_keeps_working_with_one_open_circuit(self, client, sources, fake_time):
        down(sources, "threats")
        for _ in range(4):
            data = get(client, "/reports/summary").get_json()["data"]
        assert data["unavailable_sources"] == ["threats"] and data["assets"] == 30
        assert BREAKERS.get("threats").state == OPEN and BREAKERS.get("users").state == CLOSED

    def test_status_endpoint(self, client, sources):
        down(sources, "logs")
        for _ in range(3):
            get(client, "/reports/activity")
        get(client, "/reports/incidents")
        data = get(client, "/reports/circuit-breakers").get_json()["data"]
        assert data["settings"]["failure_threshold"] == 3
        assert data["breakers"]["logs"]["state"] == OPEN and data["breakers"]["incidents"]["state"] == CLOSED
        assert data["breakers"]["logs"]["retry_in_seconds"] > 0

    @pytest.mark.parametrize("role", ["analyst", "user"])
    def test_status_endpoint_roles(self, client, role):
        assert get(client, "/reports/circuit-breakers", role).status_code == 403

    def test_reset_is_admin_only_and_audited(self, client, sources, recorder):
        down(sources, "logs")
        for _ in range(3):
            get(client, "/reports/activity")
        assert client.post("/reports/circuit-breakers/reset",
                           headers=auth_header("auditor", 7)).status_code == 403
        response = client.post("/reports/circuit-breakers/reset", headers=auth_header("admin", 1))
        assert response.status_code == 200 and response.get_json()["data"]["reset"] == 1
        assert BREAKERS.get("logs").state == CLOSED
        assert recorder.actions()[-1] == "CIRCUIT_BREAKERS_RESET"

    def test_reset_one_service(self, client, sources):
        down(sources, "logs")
        down(sources, "assets")
        for _ in range(3):
            get(client, "/reports/activity")
            get(client, "/reports/assets")
        response = client.post("/reports/circuit-breakers/reset", json={"service": "assets"},
                               headers=auth_header("admin", 1))
        assert response.status_code == 200 and response.get_json()["message"] == "Reset the assets circuit breaker to closed"
        assert BREAKERS.get("assets").state == CLOSED and BREAKERS.get("logs").state == OPEN

    @pytest.mark.parametrize("body,message", [
        ({"service": "payroll"}, "Unknown source service 'payroll'"), ({"service": None}, "Unknown source service"),
        ({"everything": True}, "Unexpected field"), ("[1, 2]", "valid JSON object"), ("{broken", "valid JSON object")])
    def test_reset_bad_body_is_400(self, client, body, message):
        kwargs = {"json": body} if isinstance(body, dict) else {"data": body, "content_type": "application/json"}
        response = client.post("/reports/circuit-breakers/reset", headers=auth_header("admin", 1), **kwargs)
        assert response.status_code == 400 and message in response.get_json()["message"]
