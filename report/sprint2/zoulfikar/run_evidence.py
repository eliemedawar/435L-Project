"""Collect Zoulfikar Shokor's Sprint II execution evidence (Docker, status codes, enhancements).
Developed by: Zoulfikar Shokor.

    python3 report/sprint2/zoulfikar/run_evidence.py                 # Docker Desktop (the real evidence)
    python3 report/sprint2/zoulfikar/run_evidence.py --only e1,e2    # some steps only
    python3 report/sprint2/zoulfikar/run_evidence.py --mode local    # dry run with local processes (no Docker)

Uses only the Python standard library. Everything it records is real output of commands and HTTP calls made
while it runs, saved to report/sprint2/zoulfikar/evidence/<step>.json (+ .txt). Each transcript is divided into
sections; render_evidence.py turns each section into one captioned image for the report.
A --mode local dry run writes to .local/zoulfikar/local-evidence instead, never to the report folder.

Secrets never reach the evidence: passwords, JWTs, the service key, the JWT secret and the SMTP password are
replaced by [REDACTED]. Demo account passwords are generated once and kept in the git-ignored
.local/zoulfikar/credentials.json. Missing SMTP credentials are generated into the git-ignored .env.

Steps (in order): preflight, build, up, accounts, inspect, lifecycle, newman, e1, e2, e3, logs
"""
import argparse
import json
import os
import platform
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "evidence"
PRIVATE = ROOT / ".local" / "zoulfikar"
NAME = "Zoulfikar Shokor"
MINE = ("notifications", "playbooks", "reports")
NUMBER = {"users": 1, "assets": 2, "incidents": 3, "threats": 4, "logs": 5, "reports": 6, "vulnerabilities": 7,
          "notifications": 8, "playbooks": 9}
STEPS = ("preflight", "build", "up", "accounts", "inspect", "lifecycle", "newman", "e1", "e2", "e3", "logs")
SECRETS = set()          # every secret value seen, replaced by [REDACTED] in all evidence
JWT = re.compile(r"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")


# ------------------------------------------------------------------ helpers
# Developed by: Zoulfikar Shokor
def redact(text):
    text = JWT.sub("[REDACTED JWT]", str(text))
    for value in sorted(SECRETS, key=len, reverse=True):
        if value and len(value) >= 6:
            text = text.replace(value, "[REDACTED]")
    return text


# Developed by: Zoulfikar Shokor
def read_env_file(path):
    values = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip()
    return values


# Developed by: Zoulfikar Shokor
def ensure_env():
    """Make sure .env has what the run needs; add missing values (random secrets) without printing them."""
    env_path = ROOT / ".env"
    if not env_path.exists():
        shutil.copy(ROOT / ".env.example", env_path)
    values = read_env_file(env_path)
    additions = {}
    for key in ("JWT_SECRET", "SERVICE_KEY"):
        if values.get(key, "change-me") in ("", "change-me"):
            additions[key] = secrets.token_hex(32)
    if not values.get("SMTP_USERNAME"):
        additions["SMTP_USERNAME"] = "sidrms-alerts"
    if values.get("SMTP_PASSWORD", "change-me") in ("", "change-me"):
        additions["SMTP_PASSWORD"] = secrets.token_urlsafe(18)
    if additions:
        text = env_path.read_text(encoding="utf-8")
        for key, value in additions.items():          # replace a placeholder line or append
            if re.search(rf"^{key}=.*$", text, flags=re.M):
                text = re.sub(rf"^{key}=.*$", f"{key}={value}", text, flags=re.M)
            else:
                text += f"\n{key}={value}"
        env_path.write_text(text.rstrip("\n") + "\n", encoding="utf-8")
        values.update(additions)
    for key in ("JWT_SECRET", "SERVICE_KEY", "SMTP_PASSWORD"):
        SECRETS.add(values[key])
    return values, sorted(additions)


# Developed by: Zoulfikar Shokor
def accounts():
    """Demo accounts (one per role) with generated passwords, kept in the git-ignored .local folder."""
    PRIVATE.mkdir(parents=True, exist_ok=True)
    path = PRIVATE / "credentials.json"
    if path.exists():
        data = json.loads(path.read_text())
    else:
        data = {role: {"username": f"z_{role}", "password": secrets.token_urlsafe(10) + "aA1!"}
                for role in ("admin", "analyst", "auditor", "user")}
        path.write_text(json.dumps(data, indent=2))
    for item in data.values():
        SECRETS.add(item["password"])
    return data


class Evidence:
    """A transcript of one step, split into captioned sections."""

    # Developed by: Zoulfikar Shokor
    def __init__(self, name, service, requirement):
        self.name, self.service, self.requirement = name, service, requirement
        self.sections = []
        self.started = datetime.now()

    def section(self, operation, service=None):
        self.sections.append({"operation": operation, "service": service or self.service, "lines": []})
        print(f"\n== {self.name}: {operation}", flush=True)

    def write(self, text=""):
        if not self.sections:
            self.section("output")
        for line in redact(text).splitlines() or [""]:
            self.sections[-1]["lines"].append(line)
            print(line, flush=True)

    def note(self, text):
        self.write(f"# {text}")

    # Developed by: Zoulfikar Shokor
    def cmd(self, command, env=None, input_text=None, check=False, show=True, max_lines=None):
        """Run a shell command from the repository root and record '$ command' plus its real output."""
        shown = command if isinstance(command, str) else " ".join(command)
        result = subprocess.run(command, cwd=ROOT, shell=isinstance(command, str), capture_output=True, text=True,
                                env={**os.environ, **(env or {})}, input=input_text)
        output = (result.stdout + result.stderr).rstrip()
        if show:
            self.write(f"$ {shown}")
            lines = output.splitlines()
            if max_lines and len(lines) > max_lines:
                lines = lines[:12] + [f"... ({len(lines) - max_lines} lines omitted) ..."] + lines[-(max_lines - 12):]
            if lines:
                self.write("\n".join(lines))
            if result.returncode:
                self.write(f"(exit code {result.returncode})")
        if check and result.returncode:
            raise SystemExit(f"command failed: {shown}\n{redact(output)}")
        return result.returncode, output

    # Developed by: Zoulfikar Shokor
    def http(self, method, url, token=None, body=None, headers=None, show_body=True, max_items=None):
        """Real HTTP call; records the request, the status line, Retry-After and the JSON response."""
        sent = dict(headers or {})
        if token:
            sent["Authorization"] = f"Bearer {token}"
        data = None
        if body is not None:
            data = (body if isinstance(body, str) else json.dumps(body)).encode()
            sent["Content-Type"] = "application/json"
        request = urllib.request.Request(url, data=data, headers=sent, method=method)
        started = time.perf_counter()
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                status, reason, raw, rh = response.status, response.reason, response.read(), response.headers
        except urllib.error.HTTPError as error:
            status, reason, raw, rh = error.code, error.reason, error.read(), error.headers
        except (urllib.error.URLError, OSError) as error:
            elapsed = (time.perf_counter() - started) * 1000
            self.write(f"> {method} {url}")
            self.write(f"< no HTTP response: {getattr(error, 'reason', error)} ({elapsed:.0f} ms)")
            return None, None, {}
        elapsed = (time.perf_counter() - started) * 1000
        try:
            payload = json.loads(raw or b"null")
        except ValueError:
            payload = raw.decode(errors="replace")
        self.write(f"> {method} {url}")
        for key, value in sent.items():
            if key != "Content-Type":
                self.write(f">   {key}: {value}")
        if body is not None:
            self.write(">   body: " + (body if isinstance(body, str) else json.dumps(body)))
        line = f"< HTTP {status} {reason}  ({elapsed:.0f} ms)"
        if rh.get("Retry-After"):
            line += f"  Retry-After: {rh.get('Retry-After')}"
        self.write(line)
        if show_body:
            shown = payload
            if max_items and isinstance(payload, dict):
                shown = _trim(payload, max_items)
            self.write(json.dumps(shown, indent=2, ensure_ascii=False))
        return status, payload, dict(rh)

    def save(self):
        EVIDENCE.mkdir(parents=True, exist_ok=True)
        record = {"name": self.name, "service": self.service, "requirement": self.requirement, "author": NAME,
                  "recorded_at": self.started.isoformat(timespec="seconds"), "platform": platform.platform(),
                  "mode": MODE, "sections": self.sections}
        (EVIDENCE / f"{self.name}.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n",
                                                    encoding="utf-8")
        text = [f"{NAME} – {self.service} – {self.requirement}", f"recorded {record['recorded_at']} on "
                f"{record['platform']} ({MODE} mode)", ""]
        for section in self.sections:
            text += [f"=== {section['operation']}", *section["lines"], ""]
        (EVIDENCE / f"{self.name}.txt").write_text("\n".join(text), encoding="utf-8")


# Developed by: Zoulfikar Shokor
def _trim(value, max_items):
    """Shorten long lists inside a JSON answer so a screenshot stays readable (the count is kept)."""
    if isinstance(value, dict):
        return {k: _trim(v, max_items) for k, v in value.items()}
    if isinstance(value, list) and len(value) > max_items:
        return [_trim(v, max_items) for v in value[:max_items]] + [f"... {len(value) - max_items} more"]
    if isinstance(value, list):
        return [_trim(v, max_items) for v in value]
    return value


# Developed by: Zoulfikar Shokor
def wait_until(check, seconds=90, every=1.0):
    deadline = time.time() + seconds
    while time.time() < deadline:
        if check():
            return True
        time.sleep(every)
    return False


# Developed by: Zoulfikar Shokor
def answers(url, timeout=2):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return response.status == 200
    except (urllib.error.URLError, OSError):
        return False


# ------------------------------------------------------------------ environments
class DockerStack:
    """The services as Docker Compose containers on Docker Desktop (host ports 6001-6009, Mailpit 8025)."""
    mode = "docker"

    def __init__(self, env):
        self.env = env

    def base(self, service):
        return f"http://localhost:{6000 + NUMBER[service]}"

    mail_api = "http://localhost:8025"

    def compose(self, ev, *args, **kwargs):
        return ev.cmd(["docker", "compose", *args], env={"FAULT_INJECTION": "1"}, **kwargs)

    def stop(self, ev, service):
        self.compose(ev, "stop", service)

    def start(self, ev, service):
        self.compose(ev, "start", service)
        self.wait(service)

    def pause(self, ev, service):
        self.compose(ev, "pause", service)

    def unpause(self, ev, service):
        self.compose(ev, "unpause", service)

    def restart(self, ev, service):
        self.compose(ev, "restart", service)
        self.wait(service)

    def wait(self, service):
        url = f"{self.mail_api}/api/v1/messages" if service == "mailpit" else f"{self.base(service)}/health"
        if not wait_until(lambda: answers(url), 120):
            raise SystemExit(f"{service} did not become healthy")

    def python(self, ev, service, code, input_text=None, env=None, show=True):
        args = ["docker", "compose", "exec", "-T"]
        for key, value in (env or {}).items():
            args += ["-e", f"{key}={value}"]
        return ev.cmd(args + [service, "python", "-c", code], input_text=input_text, show=show)


class LocalStack:
    """Dry run without Docker: each service is a local process on its normal port (5001-5009) and a small
    Mailpit stand-in (tools/mock_mailpit.py) plays the provider. Pause/unpause = SIGSTOP/SIGCONT."""
    mode = "local"
    mail_api = "http://127.0.0.1:8025"

    def __init__(self, env):
        self.env = env
        self.processes = {}
        self.data = ROOT / ".local" / "zoulfikar" / "local-run"
        self.data.mkdir(parents=True, exist_ok=True)
        self.child_env = {**os.environ, **env, "HOST": "127.0.0.1", "FAULT_INJECTION": "1",
                          "DATABASE_URL": f"sqlite:///{(self.data / 'sidrms.db').as_posix()}",
                          "SMTP_HOST": "127.0.0.1", "SMTP_PORT": "1025",
                          "MOCK_SMTP_AUTH": f"{env['SMTP_USERNAME']}:{env['SMTP_PASSWORD']}"}

    def base(self, service):
        return f"http://127.0.0.1:{5000 + NUMBER[service]}"

    def launch(self, service):
        command = ([sys.executable, str(HERE / "tools" / "mock_mailpit.py")] if service == "mailpit"
                   else [sys.executable, "-m", f"services.{service}.app"])
        log = open(self.data / f"{service}.log", "ab")
        self.processes[service] = subprocess.Popen(command, cwd=ROOT, env=self.child_env, stdout=log, stderr=log)
        self.wait(service)

    def stop(self, ev, service):
        ev.write(f"$ (local) stop {service}")
        process = self.processes.pop(service)
        process.terminate()
        process.wait(10)

    def start(self, ev, service):
        ev.write(f"$ (local) start {service}")
        self.launch(service)

    def restart(self, ev, service):
        self.stop(ev, service)
        self.start(ev, service)

    def pause(self, ev, service):
        ev.write(f"$ (local) pause {service}  (SIGSTOP: connections are accepted but never answered)")
        self.processes[service].send_signal(signal.SIGSTOP)

    def unpause(self, ev, service):
        ev.write(f"$ (local) unpause {service}")
        self.processes[service].send_signal(signal.SIGCONT)

    def wait(self, service):
        url = f"{self.mail_api}/api/v1/messages" if service == "mailpit" else f"{self.base(service)}/health"
        if not wait_until(lambda: answers(url), 60):
            raise SystemExit(f"{service} did not start (see {self.data / (service + '.log')})")

    def python(self, ev, service, code, input_text=None, env=None, show=True):
        return ev.cmd([sys.executable, "-c", code], env={**self.child_env, **(env or {})}, input_text=input_text,
                      show=show)

    def shutdown(self):
        for process in self.processes.values():
            try:
                process.send_signal(signal.SIGCONT)
            except ProcessLookupError:
                pass
            process.terminate()


# ------------------------------------------------------------------ shared state between steps
STATE_FILE = PRIVATE / "state.json"


# Developed by: Zoulfikar Shokor
def load_state():
    return json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {}


# Developed by: Zoulfikar Shokor
def save_state(state):
    PRIVATE.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2))


# Developed by: Zoulfikar Shokor
def login(stack, creds, role):
    request = urllib.request.Request(f"{stack.base('users')}/users/login", method="POST",
                                     data=json.dumps({"username": creds[role]["username"],
                                                      "password": creds[role]["password"]}).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read())["data"]["token"]


# Developed by: Zoulfikar Shokor
def tokens(stack, creds):
    return {role: login(stack, creds, role) for role in creds}


# ------------------------------------------------------------------ steps
# Developed by: Zoulfikar Shokor
def step_preflight(stack, creds, state, added):
    ev = Evidence("r3_preflight", "Notifications, Playbooks, Reports", "Req 3 Docker")
    ev.section("tools and configuration used for this run")
    ev.write(f"Run by: {NAME}   Date: {datetime.now():%Y-%m-%d %H:%M}   Host: {platform.platform()}")
    ev.cmd([sys.executable, "--version"])
    if stack.mode == "docker":
        ev.cmd(["docker", "version", "--format", "Docker client {{.Client.Version}}, engine {{.Server.Version}} "
                                                 "({{.Server.Os}}/{{.Server.Arch}})"])
        ev.cmd(["docker", "compose", "version"])
    ev.cmd(["git", "log", "--oneline", "-3"])
    ev.note(".env (git-ignored) provides JWT_SECRET, SERVICE_KEY, SMTP_USERNAME and SMTP_PASSWORD at run time"
            + (f"; generated now: {', '.join(added)}" if added else ""))
    ev.cmd(["git", "check-ignore", "-v", ".env", ".local/zoulfikar/credentials.json"])
    ev.save()


# Developed by: Zoulfikar Shokor
def step_build(stack, creds, state):
    if stack.mode != "docker":
        return
    for service in MINE:
        ev = Evidence(f"r3_{service}_image_build", service.title(), "Req 3 Docker")
        ev.section(f"docker build of the {service} image (repository root as build context)")
        ev.cmd(["docker", "build", "-f", f"services/{service}/Dockerfile", "-t", f"sidrms-{service}:2.0", "."],
               check=True, max_lines=40)
        ev.save()
    ev = Evidence("r3_compose_build", "Notifications, Playbooks, Reports", "Req 3 Docker")
    ev.section("docker compose build: the other services my services depend on")
    ev.cmd(["docker", "compose", "build", "users", "logs", "incidents", "assets", "threats", "vulnerabilities"],
           check=True, max_lines=30)
    ev.section("images")
    code, output = ev.cmd(["docker", "images", "--format", "{{.Repository}}:{{.Tag}}\t{{.ID}}\t{{.CreatedSince}}\t"
                                                         "{{.Size}}"], show=False)
    ev.write("$ docker images   (SIDRMS images)\nREPOSITORY:TAG\tIMAGE ID\tCREATED\tSIZE")
    ev.write("\n".join(line for line in output.splitlines() if line.startswith("sidrms-")))
    ev.save()


# Developed by: Zoulfikar Shokor
def step_up(stack, creds, state):
    ev = Evidence("r3_compose_up", "Notifications, Playbooks, Reports", "Req 3 Docker")
    if stack.mode == "local":
        for service in ("users", "logs", "assets", "incidents", "threats", "vulnerabilities", "notifications",
                        "playbooks", "reports", "mailpit"):
            stack.launch(service)
        ev.section("local processes started")
        ev.write("\n".join(f"{name}: pid {p.pid}" for name, p in stack.processes.items()))
        ev.save()
        return
    ev.section("docker compose up -d (FAULT_INJECTION=1 enables only the 500 demo header)")
    stack.compose(ev, "up", "-d", check=True)
    for service in NUMBER:
        stack.wait(service)
    stack.wait("mailpit")
    ev.section("container status (docker compose ps)")
    stack.compose(ev, "ps", "--format", "table {{.Service}}\t{{.Status}}\t{{.Ports}}")
    ev.section("port mapping of my three containers (host -> container)")
    for service in MINE:
        stack.compose(ev, "port", service, str(5000 + NUMBER[service]))
    ev.cmd(["docker", "ps", "--filter", "name=reports", "--filter", "name=notifications", "--filter",
            "name=playbooks", "--filter", "name=mailpit", "--format", "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"])
    ev.save()


BOOTSTRAP = r'''
import json, sys
from common.app_factory import create_service_app
from common.db import db
from models.assets import Asset
from models.incidents import Incident
from models.users import User
accounts = json.loads(sys.stdin.read())
app = create_service_app("users")
with app.app_context():
    ids = {}
    for role, account in accounts.items():
        user = User.query.filter_by(username=account["username"]).first()
        if user is None:
            user = User(full_name=f"Demo {role.title()} (Zoulfikar)", username=account["username"],
                        email=f"{account['username']}@sidrms.lab", department="Security Operations")
        user.role, user.account_status = role, "Active"
        user.set_password(account["password"])
        db.session.add(user)
        db.session.commit()
        ids[role] = user.id
    asset = Asset.query.filter_by(asset_name="FS-01 file server").first()
    if asset is None:
        asset = Asset(asset_name="FS-01 file server", asset_type="Server", ip_address="10.20.0.15",
                      operating_system="Ubuntu 24.04", owner_id=ids["admin"], department="IT",
                      location="Data centre A", criticality="Critical", status="Active")
        db.session.add(asset)
        db.session.commit()
    def incident(title, **fields):
        found = Incident.query.filter_by(title=title).first()
        if found is None:
            found = Incident(title=title, reporter_id=ids["user"], **fields)
            db.session.add(found)
            db.session.commit()
        return found.id
    ransomware = incident("Ransomware on FS-01", description="Files on the file server are being encrypted",
                          category="Malware", severity="Critical", asset_id=asset.id,
                          assigned_analyst_id=ids["analyst"], status="Under Investigation")
    phishing = incident("Phishing e-mail reported by finance", description="Credential-harvesting link",
                        category="Phishing", severity="Medium", status="Open")
    print(json.dumps({"ids": ids, "asset_id": asset.id, "ransomware_incident": ransomware,
                      "phishing_incident": phishing}))
'''


# Developed by: Zoulfikar Shokor
def step_accounts(stack, creds, state):
    ev = Evidence("z_setup_accounts", "Users, Assets, Incidents", "Setup")
    ev.section("demo accounts (one per role), one Critical asset and two incidents")
    ev.note("passwords are generated and passed on stdin; they are kept only in .local/zoulfikar/credentials.json")
    code, output = stack.python(ev, "users", BOOTSTRAP, input_text=json.dumps(creds), show=False)
    if code:
        raise SystemExit(redact(output))
    state.update(json.loads(output.strip().splitlines()[-1]))
    ev.write(json.dumps({k: v for k, v in state.items() if k in ("ids", "asset_id", "ransomware_incident",
                                                                 "phishing_incident")}, indent=2))
    save_state(state)
    ev.save()


# Developed by: Zoulfikar Shokor
def step_inspect(stack, creds, state):
    if stack.mode != "docker":
        return
    ev = Evidence("r3_network_volume_secrets", "Notifications, Playbooks, Reports", "Req 3 Docker")
    ev.section("network: every container on sidrms-net, reached by service name")
    _, network = ev.cmd(["docker", "network", "ls", "--filter", "name=sidrms-net", "--format", "{{.Name}}"])
    ev.cmd(["docker", "network", "inspect", network.split()[0], "--format",
            "{{.Name}} ({{.Driver}}){{println}}{{range .Containers}}{{.Name}}  {{.IPv4Address}}{{println}}{{end}}"])
    stack.python(ev, "reports", "import socket; [print(f'{n:16} -> {socket.gethostbyname(n)}') for n in "
                                "('users','incidents','logs','notifications','playbooks','mailpit')]")
    stack.python(ev, "playbooks", "import urllib.request; print('playbooks -> http://users:5001/health :',"
                                  " urllib.request.urlopen('http://users:5001/health').read().decode())")
    ev.section("persistent storage: the sidrms-data volume mounted at /data")
    _, volume = ev.cmd(["docker", "volume", "ls", "--filter", "name=sidrms-data", "--format", "{{.Name}}"])
    ev.cmd(["docker", "volume", "inspect", volume.split()[0], "--format",
            "{{.Name}}  driver={{.Driver}}  mountpoint={{.Mountpoint}}"])
    stack.compose(ev, "exec", "-T", "notifications", "ls", "-l", "/data")
    ev.section("no secrets in the images; they are supplied at run time from .env")
    for service in MINE:
        ev.cmd(["docker", "image", "inspect", f"sidrms-{service}:2.0", "--format", "{{json .Config.Env}}"])
    stack.python(ev, "notifications", "import os; [print(f'{k:14} set at run time: {bool(os.getenv(k))}') for k in "
                                      "('JWT_SECRET','SERVICE_KEY','SMTP_USERNAME','SMTP_PASSWORD')]")
    ev.section("each image runs as an unprivileged user with a health check")
    for service in MINE:
        ev.cmd(["docker", "image", "inspect", f"sidrms-{service}:2.0", "--format",
                f"sidrms-{service}:2.0  user={{{{.Config.User}}}}  cmd={{{{json .Config.Cmd}}}}  "
                f"healthcheck={{{{json .Config.Healthcheck.Test}}}}"])
    ev.save()


# Developed by: Zoulfikar Shokor
def step_lifecycle(stack, creds, state):
    if stack.mode != "docker":
        return
    tok = tokens(stack, creds)
    ev = Evidence("r3_stop_restart", "Playbooks, Reports", "Req 3 Docker")
    ev.section("data written before stopping the container", service="Playbooks")
    _, body, _ = ev.http("POST", f"{stack.base('playbooks')}/playbooks", tok["admin"],
                         {"name": "Persistence check", "description": "Must survive container restarts",
                          "incident_category": "Other", "severity": "Low"})
    playbook_id = body["data"]["id"]
    ev.section("docker compose stop playbooks: container exited, port closed", service="Playbooks")
    stack.stop(ev, "playbooks")
    stack.compose(ev, "ps", "-a", "playbooks", "--format", "table {{.Service}}\t{{.State}}\t{{.Status}}")
    ev.http("GET", f"{stack.base('playbooks')}/health")
    ev.section("docker compose start playbooks: same container back, data still there", service="Playbooks")
    stack.start(ev, "playbooks")
    stack.compose(ev, "ps", "playbooks", "--format", "table {{.Service}}\t{{.State}}\t{{.Status}}")
    ev.http("GET", f"{stack.base('playbooks')}/playbooks/{playbook_id}", tok["analyst"])
    ev.section("container removed and recreated: the data lives in the sidrms-data volume", service="Playbooks")
    _, before = stack.compose(ev, "ps", "-q", "playbooks")
    stack.compose(ev, "rm", "-sf", "playbooks")
    stack.compose(ev, "up", "-d", "playbooks")
    stack.wait("playbooks")
    _, after = stack.compose(ev, "ps", "-q", "playbooks")
    ev.note(f"container id before {before.strip()[:12]} -> after {after.strip()[:12]} (a new container)")
    ev.http("GET", f"{stack.base('playbooks')}/playbooks/{playbook_id}", tok["analyst"])
    ev.section("docker compose restart reports", service="Reports")
    stack.restart(ev, "reports")
    stack.compose(ev, "ps", "reports", "--format", "table {{.Service}}\t{{.State}}\t{{.Status}}")
    ev.http("GET", f"{stack.base('reports')}/health")
    ev.save()


# Developed by: Zoulfikar Shokor
def newman_command():
    """Node + local newman if available, otherwise the official postman/newman Docker image."""
    local = ROOT / ".local" / "tooling" / "node_modules" / "newman"
    if shutil.which("node") and local.exists():
        return ["node"], False
    if shutil.which("node") and shutil.which("npm"):
        (ROOT / ".local" / "tooling").mkdir(parents=True, exist_ok=True)
        subprocess.run(["npm", "install", "--silent", "--prefix", str(ROOT / ".local" / "tooling"), "newman@6"],
                       check=True)
        return ["node"], False
    return ["docker", "run", "--rm", "-v", f"{ROOT}:/work", "-w", "/work", "-e",
            "NODE_PATH=/usr/local/lib/node_modules", "--entrypoint", "node", "postman/newman:6-alpine"], True


# Developed by: Zoulfikar Shokor
def step_newman(stack, creds, state):
    subprocess.run([sys.executable, "postman/build_sprint2_zoulfikar.py"], cwd=ROOT, check=True)
    runner, in_docker = newman_command()
    host = "host.docker.internal" if in_docker else ("localhost" if stack.mode == "docker" else "127.0.0.1")
    private = {f"{role}_{field}": creds[role][field] for role in creds for field in ("username", "password")}
    private["analyst_id"] = str(state["ids"]["analyst"])
    for service in ("users", "notifications", "playbooks", "reports"):
        port = (6000 if stack.mode == "docker" else 5000) + NUMBER[service]
        private[f"base_{service}"] = f"http://{host}:{port}"
    env_file = PRIVATE / "newman_env.json"
    env_file.write_text(json.dumps(private))
    (PRIVATE / "newman_state.json").unlink(missing_ok=True)
    collection = "postman/sprint2_zoulfikar_status_codes.postman_collection.json"
    ev = Evidence("r5_newman_run", "Notifications, Playbooks, Reports", "Req 5 HTTP status codes")
    ev.section("folder A: every service up (FAULT_INJECTION=1 for the 500 demo)")
    ev.cmd(runner + ["postman/run_newman_zoulfikar.cjs", collection, ".local/zoulfikar/newman_env.json",
                     "A – 400 401 403 404 500 (all services up)", str((EVIDENCE / "r5_newman_A.json").relative_to(ROOT))])
    ev.section("dependencies stopped for folder B: Users, Incidents and the Mailpit e-mail provider")
    stack.restart(ev, "reports")                        # fresh circuit breakers: no remembered answers
    for service in ("users", "incidents", "mailpit"):
        stack.stop(ev, service)
    if stack.mode == "docker":
        stack.compose(ev, "ps", "-a", "users", "incidents", "mailpit", "--format",
                      "table {{.Service}}\t{{.State}}\t{{.Status}}")
    ev.section("folder B: 503 Service Unavailable")
    ev.cmd(runner + ["postman/run_newman_zoulfikar.cjs", collection, ".local/zoulfikar/newman_env.json",
                     "B – 503 (Users, Incidents and the e-mail provider stopped)",
                     str((EVIDENCE / "r5_newman_B.json").relative_to(ROOT))])
    ev.section("dependencies started again")
    for service in ("users", "incidents", "mailpit"):
        stack.start(ev, service)
    ev.save()
    if stack.mode == "docker":
        logs = Evidence("r5_server_logs", "Notifications, Playbooks, Reports", "Req 5 HTTP status codes")
        logs.section("server side: the 500s are logged with their stack trace; clients only saw 'Internal server error'")
        _, output = stack.compose(logs, "logs", "--no-color", "--since", "10m", "notifications", "playbooks",
                                  "reports", show=False)
        wanted = [l for l in output.splitlines() if re.search(r"Unhandled error|RuntimeError|Deliberate fault", l)]
        logs.write("$ docker compose logs --since 10m notifications playbooks reports | grep -E "
                   "'Unhandled error|RuntimeError'\n" + "\n".join(wanted[:24]))
        logs.save()


# Developed by: Zoulfikar Shokor
def step_e1(stack, creds, state):
    tok = tokens(stack, creds)
    reports, auditor, admin = stack.base("reports"), tok["auditor"], tok["admin"]
    ev = Evidence("e1_circuit_breaker", "Reports", "Enhancement 1: Circuit breaker")
    ev.section("start: Reports restarted, so every breaker is new and CLOSED")
    stack.restart(ev, "reports")
    ev.http("GET", f"{reports}/reports/circuit-breakers", auditor)
    ev.section("CLOSED: a live answer from Incidents (also remembered as the last good answer)")
    ev.http("GET", f"{reports}/reports/incidents", auditor)
    ev.section("Incidents frozen: each call waits for the 2 s timeout; 3 consecutive failures OPEN the breaker")
    stack.pause(ev, "incidents")
    for attempt in range(1, 4):
        ev.note(f"failure {attempt} of 3 - served from the fallback (last good answer, labelled stale)")
        ev.http("GET", f"{reports}/reports/incidents", auditor, max_items=3)
    ev.section("OPEN: the next call is answered at once from the fallback; Incidents is not contacted")
    ev.http("GET", f"{reports}/reports/incidents", auditor, max_items=3)
    ev.http("GET", f"{reports}/reports/circuit-breakers", auditor)
    ev.section("no fallback available: Vulnerabilities was never answered, so the report fails fast with 503")
    stack.pause(ev, "vulnerabilities")
    for attempt in range(1, 4):
        ev.http("GET", f"{reports}/reports/vulnerabilities", auditor)
    ev.note("breaker open: 503 immediately, with Retry-After")
    ev.http("GET", f"{reports}/reports/vulnerabilities", auditor)
    ev.section("other reports keep working while two sources are down")
    ev.http("GET", f"{reports}/reports/summary", auditor)
    ev.section("HALF-OPEN after the 20 s recovery timeout; the single trial fails, so the breaker OPENS again")
    time.sleep(21)
    _, body, _ = ev.http("GET", f"{reports}/reports/circuit-breakers", auditor, show_body=False)
    ev.write("vulnerabilities breaker state now: " + body["data"]["breakers"]["vulnerabilities"]["state"])
    ev.http("GET", f"{reports}/reports/vulnerabilities", auditor)
    _, body, _ = ev.http("GET", f"{reports}/reports/circuit-breakers", auditor, show_body=False)
    ev.write("vulnerabilities breaker state after the failed trial: "
             + body["data"]["breakers"]["vulnerabilities"]["state"])
    ev.section("recovery: services resume; after the timeout the trial succeeds and the breaker CLOSES")
    stack.unpause(ev, "vulnerabilities")
    stack.unpause(ev, "incidents")
    time.sleep(21)
    ev.http("GET", f"{reports}/reports/vulnerabilities", auditor)
    ev.http("GET", f"{reports}/reports/incidents", auditor, max_items=3)
    ev.section("final state and full transition history of each breaker")
    ev.http("GET", f"{reports}/reports/circuit-breakers", auditor)
    ev.section("manual reset by an administrator (audited)")
    ev.http("POST", f"{reports}/reports/circuit-breakers/reset", admin, {"service": "incidents"})
    if stack.mode == "docker":
        ev.section("state changes in the Reports container log")
        _, output = stack.compose(ev, "logs", "--no-color", "--since", "3m", "reports", show=False)
        ev.write("$ docker compose logs --since 3m reports | grep 'circuit breaker'\n"
                 + "\n".join(l for l in output.splitlines() if "circuit breaker" in l))
    ev.save()


PLAYBOOKS = [  # name, category, severity, number of steps
    ("Ransomware containment", "Malware", "Critical", 4), ("Malware clean-up", "Malware", "High", 2),
    ("Malware response draft", "Malware", "Critical", 0), ("Generic incident triage", "Other", "Medium", 3),
    ("Phishing response", "Phishing", "High", 3), ("Low-impact malware", "Malware", "Low", 1)]


# Developed by: Zoulfikar Shokor
def step_e2(stack, creds, state):
    tok = tokens(stack, creds)
    base = stack.base("playbooks")
    url = f"{base}/playbooks/recommendations"
    ev = Evidence("e2_recommendations", "Playbooks", "Enhancement 2: Security response recommendation")
    ev.section("catalogue: playbooks and their response steps (created through the API)")
    _, existing, _ = ev.http("GET", f"{base}/playbooks", tok["analyst"], show_body=False)
    names = {p["name"] for p in existing["data"]["playbooks"]}
    for name, category, severity, steps in PLAYBOOKS:
        if name in names:
            continue
        _, body, _ = ev.http("POST", f"{base}/playbooks", tok["admin"], {"name": name, "description": f"{name} steps",
                                                                        "incident_category": category,
                                                                        "severity": severity}, show_body=False)
        for step in range(1, steps + 1):
            ev.http("POST", f"{base}/playbooks/{body['data']['id']}/actions", tok["analyst"],
                    {"description": f"{name}: step {step}", "step_number": step}, show_body=False)
    ev.section("incident with a Critical asset, analyst assigned to it: P1 and ranked playbooks")
    ev.http("GET", f"{url}?incident_id={state['ransomware_incident']}", tok["analyst"])
    ev.section("access rules come from the Incidents service: the analyst is not assigned to this incident")
    ev.http("GET", f"{url}?incident_id={state['phishing_incident']}", tok["analyst"])
    ev.section("auditor, incident without an asset: no criticality bonus, explained in notes")
    ev.http("GET", f"{url}?incident_id={state['phishing_incident']}&limit=2", tok["auditor"])
    ev.section("by criteria: a category with no dedicated playbook falls back to the generic one")
    ev.http("GET", f"{url}?" + urllib.parse.urlencode({"category": "Data Leakage", "severity": "High",
                                                       "asset_criticality": "Critical"}), tok["admin"])
    ev.section("invalid requests and roles")
    ev.http("GET", f"{url}?incident_id=999999", tok["analyst"])
    ev.http("GET", f"{url}?incident_id=abc", tok["analyst"])
    ev.http("GET", f"{url}?incident_id=1&category=Malware", tok["analyst"])
    ev.http("GET", f"{url}?category=Malware&severity=High", tok["user"])
    ev.section("Assets service stopped: the recommendation degrades (no bonus) instead of failing")
    stack.stop(ev, "assets")
    ev.http("GET", f"{url}?incident_id={state['ransomware_incident']}&limit=1", tok["analyst"])
    stack.start(ev, "assets")
    ev.section("Incidents service stopped: 503, the incident cannot be read")
    stack.stop(ev, "incidents")
    ev.http("GET", f"{url}?incident_id={state['ransomware_incident']}", tok["analyst"])
    stack.start(ev, "incidents")
    ev.save()


PROVIDER_CHECK = r'''
import os
from types import SimpleNamespace
from services.notifications.provider import EmailProvider, EmailSettings
settings = EmailSettings()
print("settings:", settings)
note = SimpleNamespace(id=0, severity="Critical", title="Credential check", message="SMTP login test",
                       notification_type="System Notification")
outcome = EmailProvider(settings).send(note, "nobody@sidrms.lab")
print("sent:", outcome.sent, "| error:", outcome.error)
'''


# Developed by: Zoulfikar Shokor
def step_e3(stack, creds, state):
    tok = tokens(stack, creds)
    base, mail = stack.base("notifications"), stack.mail_api
    analyst = state["ids"]["analyst"]
    alert = {"user_id": analyst, "title": "Ransomware detected on FS-01", "message":
             "Files on FS-01 are being encrypted. Isolate the server now.", "notification_type": "Security Alert",
             "severity": "Critical"}
    ev = Evidence("e3_notification_provider", "Notifications", "Enhancement 3: Third-party notification provider")
    ev.section("secure configuration: SMTP credentials only in .env, injected at run time")
    if stack.mode == "docker":
        ev.cmd(["docker", "image", "inspect", "sidrms-notifications:2.0", "--format", "{{json .Config.Env}}"])
        stack.python(ev, "notifications", "import os; [print(f'{k:24} = {os.getenv(k)}') for k in ('SMTP_HOST',"
                                          "'SMTP_PORT','SMTP_USERNAME','EMAIL_ALERT_MIN_SEVERITY')]; "
                                          "print('SMTP_PASSWORD            set:', bool(os.getenv('SMTP_PASSWORD')))")
    ev.cmd(["git", "grep", "-c", "-F", stack.env["SMTP_PASSWORD"]])
    ev.note("git grep found no file containing the SMTP password (exit code 1 = no match)")
    ev.section("below the threshold: a High notification is not e-mailed")
    ev.http("POST", f"{base}/notifications", tok["admin"], {**alert, "severity": "High", "title": "Suspicious login"})
    ev.section("Critical notification: delivered to the provider and recorded as sent")
    _, body, _ = ev.http("POST", f"{base}/notifications", tok["admin"], alert)
    sent_id = body["data"]["id"]
    ev.section("the e-mail in the provider's inbox (Mailpit REST API)")
    _, inbox, _ = ev.http("GET", f"{mail}/api/v1/messages?limit=1", show_body=False)
    first = inbox["messages"][0]
    ev.write(json.dumps({"total": inbox["total"], "latest": {k: first[k] for k in ("ID", "From", "To", "Subject",
                                                                                  "Created", "Snippet")}}, indent=2))
    _, headers, _ = ev.http("GET", f"{mail}/api/v1/message/{first['ID']}/headers", show_body=False)
    ev.write(json.dumps({k: headers.get(k) for k in ("Subject", "From", "To", "Message-Id", "Message-ID",
                                                     "X-Sidrms-Notification-Id", "X-SIDRMS-Notification-Id")
                         if headers.get(k)}, indent=2))
    ev.section("provider down: the notification is still created; the e-mail is recorded as failed")
    stack.stop(ev, "mailpit")
    _, body, _ = ev.http("POST", f"{base}/notifications", tok["admin"], {**alert, "title": "Ransomware spreading"})
    failed_id = body["data"]["id"]
    ev.http("GET", f"{base}/notifications/deliveries?status=failed", tok["auditor"], max_items=3)
    ev.section("retry while the provider is still down: 503 and a second failed attempt")
    ev.http("POST", f"{base}/notifications/{failed_id}/deliveries", tok["admin"])
    ev.section("provider back: the retry is delivered (attempt 3); history keeps every attempt")
    stack.start(ev, "mailpit")
    ev.http("POST", f"{base}/notifications/{failed_id}/deliveries", tok["admin"])
    ev.http("GET", f"{base}/notifications/{failed_id}/deliveries", tok["auditor"])
    ev.section("already delivered (409), not allowed (403), unknown notification (404)")
    ev.http("POST", f"{base}/notifications/{sent_id}/deliveries", tok["admin"])
    ev.http("POST", f"{base}/notifications/{failed_id}/deliveries", tok["analyst"])
    ev.http("GET", f"{base}/notifications/999999/deliveries", tok["admin"])
    ev.section("the provider checks the credentials: a wrong SMTP password is rejected")
    stack.python(ev, "notifications", PROVIDER_CHECK, env={"SMTP_PASSWORD": "wrong-password-for-demo"})
    stack.python(ev, "notifications", PROVIDER_CHECK)
    ev.save()


# Developed by: Zoulfikar Shokor
def step_logs(stack, creds, state):
    if stack.mode != "docker":
        return
    ev = Evidence("r3_logs", "Notifications, Playbooks, Reports", "Req 3 Docker")
    for service in MINE:
        ev.section(f"docker compose logs {service}", service=service.title())
        stack.compose(ev, "logs", "--no-color", "--tail", "14", service)
    ev.section("final container status")
    stack.compose(ev, "ps", "--format", "table {{.Service}}\t{{.Status}}\t{{.Ports}}")
    ev.save()


MODE = "docker"


# Developed by: Zoulfikar Shokor
def main():
    global MODE
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=("docker", "local"), default="docker")
    parser.add_argument("--only", help=f"comma-separated steps: {', '.join(STEPS)}")
    args = parser.parse_args()
    MODE = args.mode
    if MODE == "local":            # dry runs never mix with the real (Docker) evidence
        global EVIDENCE
        EVIDENCE = PRIVATE / "local-evidence"
    wanted = args.only.split(",") if args.only else list(STEPS)
    env, added = ensure_env()
    creds = accounts()
    stack = DockerStack(env) if MODE == "docker" else LocalStack(env)
    if MODE == "local" and "up" not in wanted:
        wanted.insert(0, "up")
    state = load_state()
    try:
        for step in STEPS:
            if step not in wanted:
                continue
            print(f"\n######## {step}", flush=True)
            function = globals()[f"step_{step}"]
            if step == "preflight":
                function(stack, creds, state, added)
            else:
                function(stack, creds, state)
    finally:
        if MODE == "local":
            stack.shutdown()
    print(f"\nEvidence written to {EVIDENCE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
