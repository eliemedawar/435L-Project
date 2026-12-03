"""Live demonstrations of Elie Medawar's Sprint II enhancements against the Docker containers.
Developed by: Elie Medawar.

    python report/sprint2/elie/demo_enhancements.py ratelimit|mfa|health   (writes a transcript to stdout)

Passwords come from the git-ignored .local/s2_demo_credentials.json; tokens are redacted and the MFA secret
is masked in the transcript. 6-digit codes are computed with pyotp, as an authenticator app would.
"""
import base64
import json
import sys
from pathlib import Path

import pyotp
import requests

ROOT = Path(__file__).resolve().parents[3]
USERS, INCIDENTS, LOGS = "http://localhost:6001", "http://localhost:6003", "http://localhost:6005"
CREDS = json.loads((ROOT / ".local/s2_demo_credentials.json").read_text())


def show(label, response, keys=None):
    print(f"\n>>> {label}")
    print(f"    {response.request.method} {response.request.url}")
    if response.request.body:
        body = json.loads(response.request.body)
        for secret in ("password", "otp"):
            if secret in body:
                body[secret] = "[REDACTED]" if secret == "password" else body[secret]
        print(f"    request body: {json.dumps(body)}")
    extra = "".join(f"  {h}: {response.headers[h]}" for h in ("Retry-After",) if h in response.headers)
    print(f"<<< HTTP {response.status_code} {response.reason}{extra}  ({response.elapsed.total_seconds() * 1000:.0f} ms)")
    try:
        data = response.json()
    except ValueError:
        print(f"    {response.text[:300]}")
        return response
    if isinstance(data.get("data"), dict):
        for secret in ("token",):
            if secret in data["data"]:
                data["data"][secret] = "[REDACTED JWT]"
        if "secret" in data["data"]:
            value = data["data"]["secret"]
            data["data"]["secret"] = value[:4] + "*" * (len(value) - 8) + value[-4:]
            data["data"]["otpauth_uri"] = data["data"]["otpauth_uri"].replace(value, data["data"]["secret"])
    text = json.dumps(data if not keys else {k: data.get(k) for k in keys}, indent=None)
    print(f"    {text[:600]}")
    return response


def login(username, password=None, otp=None):
    body = {"username": username, "password": password or CREDS[username]}
    if otp is not None:
        body["otp"] = otp
    return requests.post(f"{USERS}/users/login", json=body, timeout=10)


def claims(token):
    payload = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))


def demo_ratelimit():
    print("RATE LIMITING – Users service, POST /users/login (default 5 attempts per 60 s per client + account)")
    for attempt in range(1, 6):
        show(f"attempt {attempt}: wrong password for 'nadia'", login("nadia", "Wrong!Passw0rd1"), ["status", "message"])
    show("attempt 6 (correct password, but the limit is reached)", login("nadia"), ["status", "message"])
    show("another account from the same client is not affected", login("rami"), ["status", "message"])
    response = requests.get(f"{LOGS}/logs/search", params={"action": "RATE_LIMITED"}, timeout=10,
                            headers={"Authorization": f"Bearer {login('admin').json()['data']['token']}"})
    print(f"\n>>> audit trail: GET {LOGS}/logs/search?action=RATE_LIMITED")
    print(f"<<< HTTP {response.status_code}: {response.json()['data']['count']} RATE_LIMITED record(s); latest: "
          f"{response.json()['data']['logs'][0]['description']}")


def demo_mfa():
    print("MULTI-FACTOR AUTHENTICATION (TOTP) – Users service")
    admin_token = login("admin").json()["data"]["token"]
    headers = {"Authorization": f"Bearer {admin_token}"}
    print(f"\n    password-only admin token claims: {claims(admin_token)}")
    setup = show("1. enrollment: POST /users/mfa/setup", requests.post(f"{USERS}/users/mfa/setup", headers=headers, timeout=10))
    totp = pyotp.TOTP(setup.json()["data"]["secret"])            # the authenticator app
    show("2. wrong confirmation code", requests.post(f"{USERS}/users/mfa/verify", json={"otp": "000000"},
                                                     headers=headers, timeout=10), ["status", "message"])
    show("3. confirmation with the app's current code", requests.post(
        f"{USERS}/users/mfa/verify", json={"otp": totp.now()}, headers=headers, timeout=10), ["status", "message"])
    show("4. login with the password only", login("admin"), ["status", "message"])
    show("5. login with a wrong code", login("admin", otp="123456"), ["status", "message"])
    good = show("6. login with password + current code", login("admin", otp=totp.now()), ["status", "message"])
    mfa_token = good.json()["data"]["token"]
    print(f"    MFA token claims: {claims(mfa_token)}")

    print("\nENFORCEMENT – deleting a user needs an administrator signed in with MFA")
    temp = requests.post(f"{USERS}/users/register", timeout=10, json={
        "full_name": "Temp Contractor", "username": "temp.contractor", "email": "temp.contractor@corp.test",
        "password": "Temp!Passw0rd1", "department": "IT"}).json()["data"]["id"]
    show(f"7. DELETE /users/{temp} with the password-only admin token",
         requests.delete(f"{USERS}/users/{temp}", headers=headers, timeout=10), ["status", "message"])
    show(f"8. DELETE /users/{temp} with the MFA admin token",
         requests.delete(f"{USERS}/users/{temp}", headers={"Authorization": f"Bearer {mfa_token}"}, timeout=10),
         ["status", "message"])
    show("9. clean-up: disable MFA again with a current code (so other demos can log in with a password)",
         requests.post(f"{USERS}/users/mfa/disable", json={"otp": totp.now()},
                       headers={"Authorization": f"Bearer {mfa_token}"}, timeout=10), ["status", "message"])


def demo_health(stage):
    print(f"HEALTH AND READINESS – {stage}")
    for name, base in (("users", USERS), ("incidents", INCIDENTS), ("logs", LOGS)):
        show(f"{name}: liveness", requests.get(f"{base}/health", timeout=5))
        show(f"{name}: readiness", requests.get(f"{base}/ready", timeout=10))


if __name__ == "__main__":
    which = sys.argv[1]
    if which == "ratelimit":
        demo_ratelimit()
    elif which == "mfa":
        demo_mfa()
    else:
        demo_health(" ".join(sys.argv[2:]) or "current state")
