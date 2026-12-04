"""Render Zoulfikar Shokor's Sprint II evidence as captioned images for the report. Developed by: Zoulfikar Shokor.

    python3 report/sprint2/zoulfikar/render_evidence.py        (needs Pillow and Playwright with a Chrome/Chromium)

Every image is a capture of genuine recorded output: the transcripts written by run_evidence.py and
collect_build_evidence.py (evidence/*.json), the Newman request/response records (evidence/r5_newman_*.json)
and the profiler reports (services/*/profiling/results/). Nothing is typed in by hand.
Captions follow the brief: Full name – Service – Requirement – Operation. Writes img/*.png and img_manifest.json.
"""
import html
import json
import os
import re
from pathlib import Path

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EVIDENCE, IMG = HERE / "evidence", HERE / "img"
NAME = "Zoulfikar Shokor"
MAX_LINES = 64
CHROME = os.environ.get("CHROME", "/usr/bin/google-chrome")

STYLE = """<style>
body{margin:0;background:#f4f6fa;font:15px Arial,Helvetica,sans-serif;color:#172033}
.cap{padding:12px 20px;font-weight:bold;font-size:16px;background:#dbe4f3}
.meta{padding:4px 20px 6px;font-size:12px;color:#475569;background:#dbe4f3}
pre{margin:0;padding:14px 20px;background:#0f172a;color:#e2e8f0;font:12.5px 'DejaVu Sans Mono',Menlo,Consolas,monospace;
line-height:1.42;white-space:pre-wrap;overflow-wrap:anywhere}
.c{color:#7dd3fc}.q{color:#fde68a}.ok{color:#86efac;font-weight:bold}.w{color:#fdba74;font-weight:bold}
.e{color:#fca5a5;font-weight:bold}.n{color:#94a3b8;font-style:italic}.h{color:#c4b5fd}
.card{padding:14px 20px;background:#fff}.card h2{font-size:14px;margin:10px 0 4px}
.card pre{background:#f8fafc;color:#0f172a;border:1px solid #cbd5e1;border-radius:6px}
.status{font:bold 16px Arial;padding:3px 10px;border-radius:6px;color:#fff}
.s2{background:#15803d}.s4{background:#b45309}.s5{background:#b91c1c}
</style>"""

shots = []


# Developed by: Zoulfikar Shokor
def colour(line):
    text = html.escape(line)
    if line.startswith("$ "):
        return f"<span class='c'>{text}</span>"
    if line.startswith("> "):
        return f"<span class='q'>{text}</span>"
    match = re.match(r"< HTTP (\d)", line)
    if match:
        return f"<span class='{ {'2': 'ok', '4': 'w', '5': 'e'}.get(match.group(1), 'ok') }'>{text}</span>"
    if line.startswith("< no HTTP response"):
        return f"<span class='e'>{text}</span>"
    if line.startswith("# "):
        return f"<span class='n'>{text}</span>"
    if re.match(r"^(=+ .*(passed|failed|error).*=+|BUILD SUCCESSFUL|.*\bPASSED\b)", line):
        return f"<span class='ok'>{text}</span>" if "failed" not in line.lower() or " 0 failed" in line else \
            f"<span class='e'>{text}</span>"
    if re.search(r"\bFAILED\b|ERROR|Traceback", line):
        return f"<span class='e'>{text}</span>"
    return text


# Developed by: Zoulfikar Shokor
def capture(page, html_text, png, width=1180):
    page.set_viewport_size({"width": width, "height": 800})
    page.set_content(f"<!doctype html><meta charset='utf-8'>{STYLE}{html_text}")
    page.screenshot(path=str(png), full_page=True)
    with Image.open(png) as image:                                # trim the empty bottom margin
        rgb = image.convert("RGB")
        background = Image.new("RGB", rgb.size, rgb.getpixel((rgb.width - 2, rgb.height - 2)))
        box = ImageChops.difference(rgb, background).getbbox()
        if box:
            rgb = rgb.crop((0, 0, rgb.width, min(rgb.height, box[3] + 10)))
        rgb.save(png, optimize=True)


# Developed by: Zoulfikar Shokor
def terminal(page, name, caption, lines, meta, group):
    if len(lines) > 2 * MAX_LINES:              # very long output: beginning and end; the .txt keeps every line
        lines = lines[:40] + [f"# ... {len(lines) - 100} lines omitted here (complete output in "
                              f"report/sprint2/zoulfikar/evidence/{group}.txt) ..."] + lines[-60:]
    chunks = [lines[i:i + MAX_LINES] for i in range(0, len(lines), MAX_LINES)] or [[]]
    for number, chunk in enumerate(chunks, 1):
        part = f" (part {number} of {len(chunks)})" if len(chunks) > 1 else ""
        image = name if len(chunks) == 1 else f"{name}_p{number}"
        body = "\n".join(colour(line) for line in chunk)
        capture(page, f"<div class='cap'>{html.escape(caption + part)}</div><div class='meta'>{html.escape(meta)}</div>"
                      f"<pre>{body}</pre>", IMG / f"{image}.png")
        shots.append({"name": image, "caption": caption + part, "section": group})


# Developed by: Zoulfikar Shokor
def transcripts(page):
    for file in sorted(EVIDENCE.glob("*.json")):
        record = json.loads(file.read_text(encoding="utf-8"))
        if "records" in record:                                   # Newman request/response records: see newman()
            continue
        where = {"docker": "services running in Docker Desktop containers",
                 "build": "build, test and profiling tools run from the service folder"}.get(record["mode"], record["mode"])
        meta = f"Recorded {record['recorded_at'].replace('T', ' ')} on {record['platform']} – {where}"
        for index, section in enumerate(record["sections"], 1):
            caption = f"{NAME} – {section['service']} – {record['requirement']} – {section['operation']}"
            terminal(page, f"{record['name']}_{index:02d}", caption, section["lines"], meta, record["name"])


# Developed by: Zoulfikar Shokor
def newman(page):
    for file in sorted(EVIDENCE.glob("r5_newman_*.json")):
        data = json.loads(file.read_text(encoding="utf-8"))
        if "records" not in data:                                 # the run transcript, rendered by transcripts()
            continue
        for number, record in enumerate(data["records"], 1):
            if "Setup:" in record["name"] and "provider is down" not in record["name"]:
                continue
            service, code, what = [part.strip() for part in record["name"].split("–", 2)]
            caption = f"{NAME} – {service} – Req 5 HTTP status codes – {code}: {what}"
            css = f"s{str(record['status'])[0]}"
            headers = {k: v for k, v in record["request_headers"].items() if k.lower() != "content-type"}
            parts = [f"<div class='cap'>{html.escape(caption)}</div>",
                     f"<div class='meta'>Newman (Postman runtime) run of postman/{data['collection']} • "
                     f"{data['executed_at']} • {record['response_time_ms']} ms</div><div class='card'>",
                     f"<h2>Request</h2><pre>{html.escape(record['method'] + ' ' + record['url'])}\n"
                     f"{html.escape(json.dumps(headers, indent=2))}</pre>"]
            if record["request"] is not None:
                parts.append(f"<h2>Request body</h2><pre>{html.escape(json.dumps(record['request'], indent=2))}</pre>")
            extra = "".join(f"  {k}: {v}" for k, v in record.get("response_headers", {}).items()
                            if k.lower() == "retry-after")
            parts.append(f"<h2>Response <span class='status {css}'>HTTP {record['status']} "
                         f"{html.escape(record['status_text'] or '')}</span>{html.escape(extra)}</h2>"
                         f"<pre>{html.escape(json.dumps(record['response'], indent=2, ensure_ascii=False))}</pre></div>")
            image = f"{file.stem}_{number:02d}"
            capture(page, "".join(parts), IMG / f"{image}.png", width=1000)
            shots.append({"name": image, "caption": caption, "section": "r5", "service": service,
                          "code": int(code)})


# Developed by: Zoulfikar Shokor
def profiler_reports(page):
    titles = {"cprofile": ("CPU profiling (cProfile)", 46), "line_profile": ("Line profiling (line_profiler)", 120),
              "memory": ("Memory profiling (memory_profiler)", 60)}
    for service in ("notifications", "playbooks", "reports"):
        results = ROOT / "services" / service / "profiling" / "results"
        for phase in ("before", "after"):
            for kind, (title, limit) in titles.items():
                lines = (results / f"{phase}_{kind}.txt").read_text(encoding="utf-8").splitlines()
                if kind == "line_profile":                    # keep timed lines and function headers only
                    lines = [l for l in lines if not re.match(r"^\s+\d+\s*$", l) and l.strip() != ""][:limit]
                else:
                    lines = lines[:limit]
                caption = f"{NAME} – {service.title()} – Req 4 {title} – {phase} optimization"
                terminal(page, f"r4_{service}_{phase}_{kind}", caption, lines,
                         f"services/{service}/profiling/results/{phase}_{kind}.txt", f"r4_{service}")


if __name__ == "__main__":
    IMG.mkdir(parents=True, exist_ok=True)
    for old in IMG.glob("*.png"):
        old.unlink()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=CHROME if Path(CHROME).exists() else None)
        page = browser.new_page(device_scale_factor=1)
        transcripts(page)
        newman(page)
        profiler_reports(page)
        browser.close()
    (HERE / "img_manifest.json").write_text(json.dumps(shots, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(shots)} images in {IMG.relative_to(ROOT)}")
