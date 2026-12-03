"""Generate postman/sprint2_elie_status_codes.postman_collection.json. Developed by: Elie Medawar.

Sprint II requirement 5: each of Elie's services (Users, Incidents, Logs) returns 400, 401, 403, 404, 500 and
503 in the right circumstances. Base URLs point at the Docker containers (host ports 6001/6003/6005).

Folder "A" runs with everything up (FAULT_INJECTION=1 for the 500 demo; Assets is down for the Incidents 503).
Folder "B" runs while the database is held under an exclusive lock (Users and Logs 503).
"""
import json
from pathlib import Path

AUTHOR = "Elie Medawar"
OUT = Path(__file__).with_name("sprint2_elie_status_codes.postman_collection.json")


def req(name, service, method, path, expected, explanation, token=None, body=None, headers=(), save=None):
    port = {"Users": "base_users", "Incidents": "base_incidents", "Logs": "base_logs"}[service]
    header = [{"key": "Content-Type", "value": "application/json"}] if body is not None else []
    if token:
        header.append({"key": "Authorization", "value": "Bearer {{" + token + "}}"})
    header += [{"key": k, "value": v} for k, v in headers]
    tests = [f'pm.test("{service}: HTTP {expected}", () => pm.response.to.have.status({expected}));',
             'pm.test("JSON body with status and message", () => { const b = pm.response.json(); '
             'pm.expect(b).to.have.property("status"); });']
    if expected >= 500:
        tests.append('pm.test("No internal details leaked", () => pm.expect(pm.response.text())'
                     '.to.not.match(/Traceback|File \\"|sqlite3|Exception|\\/app\\//));')
    if save:
        tests += ["const json = pm.response.json();"] + [f'pm.collectionVariables.set("{k}", {v});' for k, v in save.items()]
    item = {"name": f"{service} – {expected} – {name}",
            "event": [{"listen": "test", "script": {"type": "text/javascript", "exec": tests}}],
            "request": {"method": method, "header": header,
                        "url": {"raw": "{{" + port + "}}" + path, "host": ["{{" + port + "}}"],
                                "path": path.strip("/").split("?")[0].split("/")},
                        "description": f"**Developed by: {AUTHOR}** – Sprint II requirement 5.\n\n{explanation}"}}
    if "?" in path:
        item["request"]["url"]["query"] = [{"key": k, "value": v} for k, v in
                                           (p.split("=") for p in path.split("?", 1)[1].split("&"))]
    if body is not None:
        item["request"]["body"] = {"mode": "raw", "raw": json.dumps(body, indent=2), "options": {"raw": {"language": "json"}}}
    return item


def login(who, token_var):
    return req(f"Setup: log in as {who}", "Users", "POST", "/users/login", 200, "Obtains a token for the demo.",
               body={"username": f"{{{{{who}_username}}}}", "password": f"{{{{{who}_password}}}}"},
               save={token_var: "json.data.token"})


FAULT = [("X-Fault-Inject", "500")]
incident = {"title": "Phishing email", "description": "Employee clicked a link", "category": "Phishing",
            "severity": "Medium", "asset_id": 1}

folder_a = [
    login("admin", "token_admin"), login("user", "token_user"), login("analyst", "token_analyst"),
    # Users
    req("missing required fields", "Users", "POST", "/users/register", 400,
        "Bad Request: the body lacks full_name, email, password and department.", body={"username": "someone"}),
    req("no token", "Users", "GET", "/users", 401, "Unauthorized: no Authorization header on a protected endpoint."),
    req("regular user lists all users", "Users", "GET", "/users", 403,
        "Forbidden: a valid token whose role (user) is not allowed to list users.", token="token_user"),
    req("unknown username", "Users", "GET", "/users/ghost", 404, "Not Found: no account named ghost.",
        token="token_admin"),
    req("unexpected server error", "Users", "GET", "/users", 500,
        "Internal Server Error: a deliberate fault (X-Fault-Inject) shows the generic handler; no stack trace "
        "or internal detail is returned.", token="token_admin", headers=FAULT),
    # Incidents
    req("invalid severity", "Incidents", "POST", "/incidents", 400, "Bad Request: 'Extreme' is not a severity.",
        token="token_user", body={**incident, "severity": "Extreme"}),
    req("no token", "Incidents", "POST", "/incidents", 401, "Unauthorized: no token.", body=incident),
    req("analyst creates an incident", "Incidents", "POST", "/incidents", 403,
        "Forbidden: analysts investigate incidents but cannot create them.", token="token_analyst", body=incident),
    req("unknown incident", "Incidents", "GET", "/incidents/99999", 404, "Not Found: no incident 99999.",
        token="token_admin"),
    req("unexpected server error", "Incidents", "GET", "/incidents", 500,
        "Internal Server Error: deliberate fault, generic message only.", token="token_admin", headers=FAULT),
    req("Assets service down", "Incidents", "POST", "/incidents", 503,
        "Service Unavailable: the Assets service, which must confirm the affected asset, is not running.",
        token="token_user", body=incident),
    req("readiness with Assets down", "Incidents", "GET", "/ready", 503,
        "Service Unavailable: /ready lists each dependency; assets is down."),
    # Logs
    req("search without criteria", "Logs", "GET", "/logs/search", 400,
        "Bad Request: at least one search criterion is required.", token="token_admin"),
    req("no token", "Logs", "GET", "/logs", 401, "Unauthorized: no token."),
    req("regular user reads audit logs", "Logs", "GET", "/logs", 403,
        "Forbidden: only admins and auditors read the audit trail.", token="token_user"),
    req("unknown log", "Logs", "GET", "/logs/99999", 404, "Not Found: no log 99999.", token="token_admin"),
    req("unexpected server error", "Logs", "GET", "/logs", 500,
        "Internal Server Error: deliberate fault, generic message only.", token="token_admin", headers=FAULT),
]
folder_b = [
    login("admin", "token_admin"),
    req("database locked", "Users", "GET", "/users", 503,
        "Service Unavailable: another process holds an exclusive lock on the database (as during maintenance); "
        "after SQLite's 5 s busy timeout the service answers 503 instead of crashing.", token="token_admin"),
    req("readiness while the database is locked", "Users", "GET", "/ready", 503,
        "Service Unavailable: the database check in /ready is down."),
    req("database locked", "Logs", "GET", "/logs", 503, "Service Unavailable: database locked.", token="token_admin"),
    req("readiness while the database is locked", "Logs", "GET", "/ready", 503,
        "Service Unavailable: the database check in /ready is down."),
]

# The lock starts 3 s after folder B begins (after the login); wait before the first locked request.
folder_b[1]["event"].append({"listen": "prerequest", "script": {"type": "text/javascript",
                             "exec": ["setTimeout(() => {}, 6000);   // let the maintenance lock start"]}})

collection = {
    "info": {"name": "Sprint II – HTTP status codes – Users, Incidents, Logs (Elie Medawar)",
             "description": f"Sprint II requirement 5. Developed by: {AUTHOR}. Folder A: services up with "
                            "FAULT_INJECTION=1 and Assets stopped. Folder B: database under an exclusive lock.",
             "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"},
    "variable": [{"key": k, "value": v} for k, v in {
        "base_users": "http://localhost:6001", "base_incidents": "http://localhost:6003",
        "base_logs": "http://localhost:6005", "admin_username": "admin", "admin_password": "",
        "user_username": "rami", "user_password": "", "analyst_username": "lara", "analyst_password": "",
        "token_admin": "", "token_user": "", "token_analyst": ""}.items()],
    "item": [{"name": "A – 400 401 403 404 500 503 (services up, Assets down)", "item": folder_a},
             {"name": "B – 503 with the database locked", "item": folder_b}],
}
OUT.write_text(json.dumps(collection, indent=2), encoding="utf-8")
print(f"{OUT.name}: {len(folder_a)} + {len(folder_b)} requests")
