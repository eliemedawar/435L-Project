"""Generate postman/sprint2_zoulfikar_status_codes.postman_collection.json. Developed by: Zoulfikar Shokor.

Sprint II requirement 5: each of Zoulfikar's services (Notifications, Playbooks, Reports) returns 400, 401, 403,
404, 500 and 503 in the right circumstances, with the same JSON error shape {"status": "error", "message": ...}.
Base URLs point at the Docker containers (host ports 6008, 6009, 6006; Users on 6001 for logging in).

Folder "A" runs with every service up and FAULT_INJECTION=1 (the 500 demo).
Folder "B" runs after Users, Incidents and the Mailpit e-mail provider are stopped (the 503s).

    python postman/build_sprint2_zoulfikar.py
"""
import json
from pathlib import Path

AUTHOR = "Zoulfikar Shokor"
OUT = Path(__file__).with_name("sprint2_zoulfikar_status_codes.postman_collection.json")
BASES = {"Users": "base_users", "Notifications": "base_notifications", "Playbooks": "base_playbooks",
         "Reports": "base_reports"}
FAULT = [("X-Fault-Inject", "500")]


# Developed by: Zoulfikar Shokor
def req(name, service, method, path, expected, explanation, token=None, body=None, headers=(), save=None):
    base = BASES[service]
    header = [{"key": "Content-Type", "value": "application/json"}] if body is not None else []
    if token:
        header.append({"key": "Authorization", "value": "Bearer {{" + token + "}}"})
    header += [{"key": k, "value": v} for k, v in headers]
    tests = [f'pm.test("{service}: HTTP {expected}", () => pm.response.to.have.status({expected}));',
             'pm.test("JSON body with status and message", () => { const b = pm.response.json(); '
             'pm.expect(b).to.have.property("status"); });']
    if expected >= 400 and path not in ("/ready",):
        tests.append('pm.test("Consistent error shape", () => { const b = pm.response.json(); '
                     'pm.expect(b.status).to.eql("error"); pm.expect(b.message).to.be.a("string"); });')
    if expected >= 500:
        tests.append('pm.test("No internal details leaked", () => pm.expect(pm.response.text())'
                     '.to.not.match(/Traceback|File \\"|sqlite3|Exception|RuntimeError|\\/app\\//));')
    if save:
        # Saved as collection variables (Postman app) and environment values (read back by the Newman runner).
        tests += ["const json = pm.response.json();"] + [f'pm.collectionVariables.set("{k}", {v}); pm.environment.set("{k}", {v});'
                                                         for k, v in save.items()]
    raw_path = path.split("?")[0]
    item = {"name": f"{service} – {expected} – {name}",
            "event": [{"listen": "test", "script": {"type": "text/javascript", "exec": tests}}],
            "request": {"method": method, "header": header,
                        "url": {"raw": "{{" + base + "}}" + path, "host": ["{{" + base + "}}"],
                                "path": raw_path.strip("/").split("/")},
                        "description": f"**Developed by: {AUTHOR}** – Sprint II requirement 5.\n\n{explanation}"}}
    if "?" in path:
        item["request"]["url"]["query"] = [{"key": k, "value": v} for k, v in
                                           (p.split("=") for p in path.split("?", 1)[1].split("&"))]
    if body is not None:
        item["request"]["body"] = {"mode": "raw", "raw": body if isinstance(body, str) else json.dumps(body, indent=2),
                                   "options": {"raw": {"language": "json"}}}
    return item


# Developed by: Zoulfikar Shokor
def login(who, token_var):
    return req(f"Setup: log in as {who}", "Users", "POST", "/users/login", 200, "Obtains a token for the demo.",
               body={"username": f"{{{{{who}_username}}}}", "password": f"{{{{{who}_password}}}}"},
               save={token_var: "json.data.token"})


critical = {"user_id": "{{analyst_id}}", "title": "Ransomware detected on FS-01",
            "message": "Encrypted files found on the file server", "notification_type": "Security Alert",
            "severity": "Critical"}
playbook = {"name": "Status-code demo playbook", "description": "Used by the Sprint II status-code collection",
            "incident_category": "Malware", "severity": "High"}


# Developed by: Zoulfikar Shokor
def raw_json(value):
    """JSON text where {{variables}} used as numbers stay unquoted (Postman substitutes them as text)."""
    return json.dumps(value, indent=2).replace('"{{analyst_id}}"', "{{analyst_id}}")


folder_a = [
    login("admin", "token_admin"), login("analyst", "token_analyst"), login("auditor", "token_auditor"),
    login("user", "token_user"),
    req("Setup: create a playbook", "Playbooks", "POST", "/playbooks", 201, "A playbook reused by folder B.",
        token="token_admin", body=playbook, save={"playbook_id": "json.data.id"}),
    # Notifications
    req("invalid severity", "Notifications", "POST", "/notifications", 400,
        "Bad Request: 'Urgent' is not one of Low, Medium, High, Critical.", token="token_admin",
        body=raw_json({**critical, "severity": "Urgent"})),
    req("no token", "Notifications", "GET", "/notifications/user/{{analyst_id}}", 401,
        "Unauthorized: no Authorization header on a protected endpoint."),
    req("analyst creates a notification", "Notifications", "POST", "/notifications", 403,
        "Forbidden: only administrators (and other services, with the service key) create notifications.",
        token="token_analyst", body=raw_json(critical)),
    req("unknown notification", "Notifications", "GET", "/notifications/999999", 404,
        "Not Found: there is no notification 999999.", token="token_admin"),
    req("unexpected server error", "Notifications", "GET", "/notifications/search?severity=Critical", 500,
        "Internal Server Error: a deliberate fault (X-Fault-Inject, only when FAULT_INJECTION=1) shows the generic "
        "handler; no stack trace or internal detail is returned.", token="token_admin", headers=FAULT),
    # Playbooks
    req("invalid incident category", "Playbooks", "POST", "/playbooks", 400,
        "Bad Request: 'Ransomware' is not an incident category.", token="token_admin",
        body={**playbook, "incident_category": "Ransomware"}),
    req("no token", "Playbooks", "GET", "/playbooks", 401, "Unauthorized: no token."),
    req("regular user reads the playbooks", "Playbooks", "GET", "/playbooks", 403,
        "Forbidden: response playbooks are for administrators, analysts and auditors.", token="token_user"),
    req("unknown playbook", "Playbooks", "GET", "/playbooks/999999", 404, "Not Found: no playbook 999999.",
        token="token_analyst"),
    req("unexpected server error", "Playbooks", "GET", "/playbooks", 500,
        "Internal Server Error: deliberate fault, generic message only.", token="token_analyst", headers=FAULT),
    # Reports
    req("reset an unknown circuit breaker", "Reports", "POST", "/reports/circuit-breakers/reset", 400,
        "Bad Request: 'payroll' is not a source service.", token="token_admin", body={"service": "payroll"}),
    req("no token", "Reports", "GET", "/reports/summary", 401, "Unauthorized: no token."),
    req("analyst reads a report", "Reports", "GET", "/reports/summary", 403,
        "Forbidden: reports are for administrators and auditors.", token="token_analyst"),
    req("unknown report", "Reports", "GET", "/reports/payroll", 404, "Not Found: there is no payroll report.",
        token="token_auditor"),
    req("unexpected server error", "Reports", "GET", "/reports/summary", 500,
        "Internal Server Error: deliberate fault, generic message only.", token="token_auditor", headers=FAULT),
]
folder_b = [
    req("Setup: Critical notification while the provider is down", "Notifications", "POST", "/notifications", 201,
        "The notification is still created (in-app delivery never depends on the e-mail provider); its e-mail "
        "delivery is recorded as failed.", token="token_admin", body=raw_json(critical),
        save={"critical_notification_id": "json.data.id"}),
    req("e-mail provider down", "Notifications", "POST", "/notifications/{{critical_notification_id}}/deliveries", 503,
        "Service Unavailable: retrying the e-mail while the Mailpit provider is stopped; the failed attempt is "
        "recorded.", token="token_admin"),
    req("Users service down", "Playbooks", "POST", "/playbooks/{{playbook_id}}/actions", 503,
        "Service Unavailable: the Users service, which must confirm that the assigned user exists and is Active, "
        "is stopped.", token="token_analyst",
        body=raw_json({"description": "Isolate the host", "step_number": 1, "assigned_user_id": "{{analyst_id}}"})),
    req("readiness with Users and Incidents down", "Playbooks", "GET", "/ready", 503,
        "Service Unavailable: /ready lists each dependency; users and incidents are down."),
    req("Incidents service down", "Reports", "GET", "/reports/incidents", 503,
        "Service Unavailable: the incident report cannot be built without the Incidents service.",
        token="token_auditor"),
    req("readiness with sources down", "Reports", "GET", "/ready", 503,
        "Service Unavailable: /ready shows which source services are down."),
]

collection = {
    "info": {"name": "Sprint II – HTTP status codes – Notifications, Playbooks, Reports (Zoulfikar Shokor)",
             "description": f"Sprint II requirement 5. Developed by: {AUTHOR}. Folder A: every service up with "
                            "FAULT_INJECTION=1. Folder B: Users, Incidents and the Mailpit provider stopped.",
             "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"},
    "variable": [{"key": k, "value": v} for k, v in {
        "base_users": "http://localhost:6001", "base_notifications": "http://localhost:6008",
        "base_playbooks": "http://localhost:6009", "base_reports": "http://localhost:6006",
        "admin_username": "", "admin_password": "", "analyst_username": "", "analyst_password": "",
        "auditor_username": "", "auditor_password": "", "user_username": "", "user_password": "",
        "analyst_id": "", "token_admin": "", "token_analyst": "", "token_auditor": "", "token_user": "",
        "playbook_id": "", "critical_notification_id": ""}.items()],
    "item": [{"name": "A – 400 401 403 404 500 (all services up)", "item": folder_a},
             {"name": "B – 503 (Users, Incidents and the e-mail provider stopped)", "item": folder_b}],
}

if __name__ == "__main__":
    OUT.write_text(json.dumps(collection, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{OUT.name}: {len(folder_a)} + {len(folder_b)} requests")
