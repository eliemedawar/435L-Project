"""Render Elie Medawar's Sprint II evidence (genuine command output and Newman records) as captioned images.
Developed by: Elie Medawar.

    python report/sprint2/elie/render_evidence.py        (needs Microsoft Edge; uses global Pillow)

Every image is a capture of real output saved in report/sprint2/elie/evidence/ or services/*/profiling/results/.
Captions follow the brief: Full name – Service – Requirement – Operation.
"""
import html
import json
import subprocess
import time
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
EVIDENCE, IMG, PAGES = HERE / "evidence", HERE / "img", HERE / "pages"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
NAME = "Elie Medawar"
SERVICE_TITLE = {"users": "Users", "incidents": "Incidents", "logs": "Logs"}

TERMINAL = ("<style>body{margin:0;background:#f4f6fa;font:15px Arial;color:#172033}"
            ".cap{padding:14px 22px;font-weight:bold;font-size:17px;background:#dbe4f3}"
            "pre{margin:0;padding:16px 22px;background:#0f172a;color:#e2e8f0;font:13px Consolas,monospace;"
            "line-height:1.45;white-space:pre-wrap;overflow-wrap:anywhere}</style>")
CARD = ("<style>body{font:15px Arial;margin:26px;color:#172033;background:#f7f9fc}h1{font-size:19px}h2{font-size:16px;"
        "margin:14px 0 6px}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:white;border:1px solid #cbd5e1;"
        "border-radius:6px;padding:12px;font:13px Consolas;line-height:1.4}.status{font:bold 18px Arial;padding:4px 10px;"
        "border-radius:6px;color:white}.ok{background:#15803d}.err{background:#b91c1c}.warn{background:#b45309}"
        "small{color:#475569}</style>")

shots = []


def capture(page, png, width=1250):
    png.unlink(missing_ok=True)
    profile = ROOT / ".local/edge-profiles" / png.stem
    for attempt in range(8):
        subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                        f"--user-data-dir={profile}", "--force-device-scale-factor=1",
                        f"--window-size={width},5000", f"--screenshot={png}", page.as_uri()],
                       capture_output=True, timeout=90)
        if png.exists():
            break
        time.sleep(1 + attempt)
    else:
        raise RuntimeError(f"Edge did not produce {png.name}")
    with Image.open(png) as image:
        rgb = image.convert("RGB")
        bg = Image.new("RGB", rgb.size, rgb.getpixel((rgb.width - 2, rgb.height - 2)))
        box = ImageChops.difference(rgb, bg).getbbox()
        if box:
            rgb = rgb.crop((0, 0, rgb.width, min(rgb.height, box[3] + 12)))
        rgb.save(png)


def terminal(name, caption, text, explanation, section):
    page = PAGES / f"{name}.html"
    page.write_text(f"<!doctype html><meta charset='utf-8'>{TERMINAL}<div class='cap'>{html.escape(caption)}</div>"
                    f"<pre>{html.escape(text.rstrip())}</pre>", encoding="utf-8")
    capture(page, IMG / f"{name}.png")
    shots.append(dict(name=name, caption=caption, explanation=explanation, section=section))


def text_of(path, max_lines=None, skip=None):
    lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    if skip:
        lines = [line for line in lines if not any(s in line for s in skip)]
    if max_lines and len(lines) > max_lines:
        lines = lines[:max_lines] + [f"... ({len(lines) - max_lines} more lines in {Path(path).name})"]
    return "\n".join(lines)


def newman(record_file, section):
    data = json.loads((EVIDENCE / record_file).read_text(encoding="utf-8"))
    for number, record in enumerate(data["records"], 1):
        if "Setup:" in record["name"]:
            continue
        service, code, what = [part.strip() for part in record["name"].split("–", 2)]
        cls = "ok" if record["status"] < 400 else ("warn" if record["status"] < 500 else "err")
        caption = f"{NAME} – {service} – Req 5 HTTP status codes – {code}: {what}"
        headers = {k: v for k, v in record["request_headers"].items() if k.lower() != "content-type"}
        page = PAGES / f"r5_{record_file[:-5]}_{number:02}.html"
        page.write_text("\n".join([
            f"<!doctype html><meta charset='utf-8'>{CARD}<h1>{html.escape(caption)}</h1>",
            f"<small>Newman (Postman runtime) execution against the Docker container • {data['executed_at']} • "
            f"{record['response_time_ms']} ms</small>",
            f"<h2>Request</h2><pre>{html.escape(record['method'] + ' ' + record['url'])}\n"
            f"{html.escape(json.dumps(headers, indent=2))}</pre>",
            (f"<h2>Request body</h2><pre>{html.escape(json.dumps(record['request'], indent=2))}</pre>"
             if record["request"] is not None else ""),
            f"<h2>Response <span class='status {cls}'>HTTP {record['status']} {html.escape(record['status_text'] or '')}"
            f"</span></h2><pre>{html.escape(json.dumps(record['response'], indent=2))}</pre>"]), encoding="utf-8")
        png_name = page.stem
        capture(page, IMG / f"{png_name}.png")
        shots.append(dict(name=png_name, caption=caption, section=section, service=service, code=int(code),
                          explanation=""))


def main():
    for folder in (IMG, PAGES):
        folder.mkdir(parents=True, exist_ok=True)
    for svc, title in SERVICE_TITLE.items():
        terminal(f"r1_{svc}_help", f"{NAME} – {title} – Req 1 Makefile – make help lists the targets",
                 text_of(EVIDENCE / f"r1_{svc}_make_help.txt"), "", f"r1_{svc}")
        terminal(f"r1_{svc}_build", f"{NAME} – {title} – Req 1 PyBuilder – make build (clean, run_tests, package, publish)",
                 text_of(EVIDENCE / f"r1_{svc}_make_build.txt", skip=("Processing plugin", "Processing dependency")),
                 "", f"r1_{svc}")
        terminal(f"r2_{svc}_tests", f"{NAME} – {title} – Req 2 Pytest – make test (temporary database, all tests)",
                 text_of(EVIDENCE / f"r2_{svc}_make_test.txt"), "", f"r2_{svc}")
        terminal(f"r4_{svc}_coverage", f"{NAME} – {title} – Req 4 Coverage – make coverage (pytest-cov, service code only)",
                 text_of(EVIDENCE / f"r4_{svc}_coverage.txt"), "", f"r4_{svc}")
        results = ROOT / "services" / svc / "profiling" / "results"
        for phase in ("before", "after"):
            terminal(f"r4_{svc}_{phase}_cprofile", f"{NAME} – {title} – Req 4 CPU profiling (cProfile) – {phase} optimization",
                     text_of(results / f"{phase}_cprofile.txt", max_lines=42), "", f"r4_{svc}")
            terminal(f"r4_{svc}_{phase}_lines", f"{NAME} – {title} – Req 4 Line profiling (line_profiler) – {phase} optimization",
                     text_of(results / f"{phase}_line_profile.txt", max_lines=95), "", f"r4_{svc}")
            terminal(f"r4_{svc}_{phase}_memory", f"{NAME} – {title} – Req 4 Memory profiling (memory_profiler) – {phase} optimization",
                     text_of(results / f"{phase}_memory.txt", max_lines=45), "", f"r4_{svc}")
        terminal(f"r4_{svc}_summary", f"{NAME} – {title} – Req 4 Before/after measurements (results/summary.csv)",
                 text_of(results / "summary.csv"), "", f"r4_{svc}")
    terminal("r3_build", f"{NAME} – Users, Incidents, Logs – Req 3 Docker – image build (docker compose build)",
             text_of(EVIDENCE / "r3_docker_build.txt", max_lines=60), "", "r3")
    terminal("r3_images_ps_ports", f"{NAME} – Users, Incidents, Logs – Req 3 Docker – images, running containers and port mapping",
             text_of(EVIDENCE / "r3_docker_images_ps_ports.txt"), "", "r3")
    terminal("r3_logs", f"{NAME} – Users, Incidents, Logs – Req 3 Docker – container logs", text_of(EVIDENCE / "r3_docker_logs.txt"), "", "r3")
    terminal("r3_stop_restart", f"{NAME} – Logs, Incidents – Req 3 Docker – stopping, starting and restarting containers",
             text_of(EVIDENCE / "r3_docker_stop_restart.txt"), "", "r3")
    terminal("r3_network_volume", f"{NAME} – Users, Logs – Req 3 Docker – network and persistent volume",
             text_of(EVIDENCE / "r3_docker_network_volume.txt"), "", "r3")
    terminal("r3_secrets", f"{NAME} – Users – Req 3 Docker – no secrets in the image, supplied at run time",
             text_of(EVIDENCE / "r3_docker_secrets.txt"), "", "r3")
    newman("r5_newman_A.json", "r5")
    newman("r5_newman_B.json", "r5")
    terminal("r5_database_lock", f"{NAME} – Users, Logs – Req 5 HTTP status codes – 503: database held under an exclusive lock",
             text_of(EVIDENCE / "r5_database_lock.txt"), "", "r5")
    terminal("r5_server_logs", f"{NAME} – Users, Incidents, Logs – Req 5 HTTP status codes – server-side log of the 500s and 503s",
             text_of(EVIDENCE / "r5_server_logs.txt", max_lines=40), "", "r5")
    terminal("e1_rate_limit", f"{NAME} – Users – Enhancement: Rate limiting – 5 attempts allowed, 6th rejected with 429",
             text_of(EVIDENCE / "e1_rate_limit.txt"), "", "e1")
    terminal("e1_rate_limit_config", f"{NAME} – Users – Enhancement: Rate limiting – configurable limit (3 per 30 s)",
             text_of(EVIDENCE / "e1_rate_limit_config.txt"), "", "e1")
    terminal("e2_mfa", f"{NAME} – Users – Enhancement: MFA (TOTP) – enrollment, verification and enforcement",
             text_of(EVIDENCE / "e2_mfa.txt"), "", "e2")
    terminal("e3_health", f"{NAME} – Users, Incidents, Logs – Enhancement: Health and readiness – healthy and unhealthy states",
             text_of(EVIDENCE / "e3_health.txt"), "", "e3")
    (HERE / "img_manifest.json").write_text(json.dumps(shots, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{len(shots)} images in {IMG.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
