"""Tests for the six Security Reports (aggregation rules, roles, partial and total source outages).
Developed by: Zoulfikar Shokor."""
import pytest

from common.testing import auth_header
from services.reports.routes_a import ReportBuilder, ReportSourceUnavailable
from services.reports.tests.conftest import STATS, down

ALL_REPORTS = ("summary", "incidents", "activity", "assets", "threats", "vulnerabilities")


# Developed by: Zoulfikar Shokor
def get(client, report, role="auditor"):
    return client.get(f"/reports/{report}", headers=auth_header(role, 7, f"{role}7"))


class TestReportBuilder:
    def test_envelope(self, app, sources):
        from flask import g
        with app.test_request_context():
            g.user = {"username": "audrey"}
            report = ReportBuilder("demo").build({"value": 1})
        assert report["report_type"] == "demo" and report["generated_by"] == "audrey"
        assert report["value"] == 1 and "unavailable_sources" not in report
        assert report["generated_at"].endswith("Z") or "T" in report["generated_at"]

    def test_optional_source_down_is_recorded(self, app, sources):
        down(sources, "threats")
        builder = ReportBuilder("demo")
        assert builder.collect("threats") == {}
        assert builder.unavailable == ["threats"]

    def test_required_source_down_raises_503(self, app, sources):
        down(sources, "logs")
        with pytest.raises(ReportSourceUnavailable) as error:
            ReportBuilder("activity").collect("logs", required=True)
        assert error.value.status_code == 503
        assert "logs service is unavailable" in error.value.message

    def test_non_200_answer_counts_as_unavailable(self, app, sources):
        sources[("assets", "/internal/stats")] = (500, None)
        builder = ReportBuilder("demo")
        assert builder.collect("assets") == {} and builder.unavailable == ["assets"]


class TestReportContents:
    def test_summary_combines_four_sources(self, client, sources):
        data = get(client, "summary").get_json()["data"]
        assert data["users"] == 12 and data["assets"] == 30 and data["incidents"] == 20
        assert data["open_incidents"] == 8 and data["critical_incidents"] == 3
        assert data["threats"] == 14 and data["critical_threats"] == 3

    def test_incident_report(self, client, sources):
        data = get(client, "incidents").get_json()["data"]
        assert data["unassigned_open_incidents"] == 3
        assert data["incidents_by_category"] == STATS["incidents"]["by_category"]

    def test_activity_failed_login_rate(self, client, sources):
        data = get(client, "activity").get_json()["data"]
        assert data["failed_login_attempts"] == 12 and data["failed_login_rate_percent"] == 15.0

    def test_activity_rate_with_no_logins_is_zero_not_division_error(self, client, sources):
        sources[("logs", "/internal/stats")][1].update(login_attempts=0, successful_logins=0, failed_logins=0)
        assert get(client, "activity").get_json()["data"]["failed_login_rate_percent"] == 0.0

    def test_asset_threat_vulnerability_reports(self, client, sources):
        assert get(client, "assets").get_json()["data"]["critical_assets"] == 6
        assert get(client, "threats").get_json()["data"]["threats_by_type"]["Domain"] == 5
        assert get(client, "vulnerabilities").get_json()["data"]["critical_vulnerabilities"] == 2


class TestRoles:
    @pytest.mark.parametrize("report", ALL_REPORTS)
    @pytest.mark.parametrize("role", ["admin", "auditor"])
    def test_allowed(self, client, sources, report, role):
        assert get(client, report, role).status_code == 200

    @pytest.mark.parametrize("report", ALL_REPORTS)
    @pytest.mark.parametrize("role", ["analyst", "user"])
    def test_forbidden(self, client, sources, report, role, recorder):
        assert get(client, report, role).status_code == 403
        assert recorder.actions() == ["UNAUTHORIZED_ACCESS"]

    @pytest.mark.parametrize("report", ALL_REPORTS)
    def test_no_token(self, client, sources, report):
        response = client.get(f"/reports/{report}")
        assert response.status_code == 401 and response.get_json()["status"] == "error"

    def test_unknown_report_404(self, client, sources):
        assert get(client, "payroll").status_code == 404


class TestSourceOutages:
    @pytest.mark.parametrize("report,source,report_type", [
        ("incidents", "incidents", "incident"), ("activity", "logs", "activity"), ("assets", "assets", "asset"),
        ("threats", "threats", "threat"), ("vulnerabilities", "vulnerabilities", "vulnerability")])
    def test_required_source_down_503(self, client, sources, report, source, report_type):
        down(sources, source)
        response = get(client, report)
        assert response.status_code == 503
        assert response.get_json() == {"status": "error", "message":
                                       f"Cannot generate the {report_type} report: the {source} service is unavailable"}

    def test_summary_degrades_when_one_source_is_down(self, client, sources):
        down(sources, "threats")
        response = get(client, "summary")
        data = response.get_json()["data"]
        assert response.status_code == 200
        assert data["unavailable_sources"] == ["threats"] and data["threats"] is None and data["users"] == 12

    def test_summary_with_every_source_down_still_answers(self, client, recorder):
        data = get(client, "summary").get_json()["data"]
        assert data["unavailable_sources"] == ["users", "assets", "incidents", "threats"]

    def test_other_reports_unaffected_by_unrelated_outage(self, client, sources):
        down(sources, "logs")
        assert get(client, "incidents").status_code == 200
