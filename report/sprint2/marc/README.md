# Marc Bteich — Sprint II delivery

The implementation extends the existing Assets, Threats and Vulnerabilities services. `sprint1-final` identifies the verified original Sprint I commit `e639228053fa6588ca9091fca1b3defeaa5c1a18`. Work is on local `sprint2`; publication uses the separate Marc-owned `s2/marc-engineering` branch and a draft PR to `main`, following the prompt’s PR workflow and the team’s merged Sprint I PR. Shared branches are not pushed or merged by this delivery.

Read `Marc_Bteich_Sprint2.docx` for the standalone contribution. `SECTIONS.md` uses the plan's numbered chapters and `[[img:NAME]]` tags so Elie's unchanged team builder embeds each image beside its explanation; `img_manifest.json` supplies the captions. The screenshots show actual logs, HTTP responses, profiler output, generated coverage reports and GitHub history. They do not imitate Postman desktop. `evidence/` retains raw outputs, including the initial legacy fixture failure and successful corrected run.

The follow-up audit read the newly available `SPRINT2_PLAN.md` in full. `PLAN_AUDIT.md` records the requirement-by-requirement results and the specific corrections. The plan and other instruction files remain outside Git. `sprint2` exists locally; the published branch is `s2/marc-engineering`, PR #3 targets `main`, and there is no remote branch named `sprint2`.

## Reproduce

From each owned service folder, run `make install`, `make build`, `make test`, `make package`, `make coverage`, and `make profile`. A GNU Make installation and the project virtual environment are required. Windows execution used `C:/msys64/usr/bin/make.exe`; the runner adds its directory and `.venv/Scripts` to PATH.

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest services/assets/tests services/threats/tests services/vulnerabilities/tests -q
.\.venv\Scripts\python.exe postman/build_sprint2_marc.py
.\.venv\Scripts\python.exe report/sprint2/marc/execute_http.py
.\.venv\Scripts\python.exe report/sprint2/marc/benchmark_indexes.py
docker compose -p marc-sprint2 up -d --build users logs assets threats vulnerabilities threat-feed
.\.venv\Scripts\python.exe report/sprint2/marc/docker_evidence.py
.\.venv\Scripts\python.exe report/sprint2/marc/render_evidence.py
.\.venv\Scripts\python.exe report/sprint2/marc/build_sections.py
```

The HTTP evidence runner requires the portable Node/Newman installation documented in `report/TOOLS.md`, stored privately under `.local`. Report dependencies are listed in `requirements-report.txt`; install Chromium with Playwright if needed. All fixture databases are temporary or in the separate Compose volume. The evidence scripts never use the existing `database/sidrms.db`.

Baseline profiles were captured before changes. Each service now has `profiling/workload.py` and `profiling/run_profiles.py`, as required by the plan. The fixture and request functions were moved unchanged during the audit; AST comparison and a real 50-request smoke run verify this relocation. Historical before/after profiles are retained. Do not label a new run of optimized code as a baseline. Intermediate statistics-only and pre-recent-index results remain available, and the summary CSV identifies every measurement.

Existing databases can receive Marc’s indexes through an explicit command such as `python -m database.migrate --database-url sqlite:///ABSOLUTE_TEST_COPY_PATH`. The migration is additive and repeatable. An old database’s Users MFA columns remain the Users owner’s migration responsibility; new schema files align with that model. Do not run a migration on the original database merely to regenerate evidence.

## Explain in the demo

- Assets cache: authorization runs before lookup; serialized copies avoid mutable ORM/session leakage; local mutations invalidate after commit; other-process writes can be stale for up to the TTL. Disabling caching does not disable authorization.
- Threat feed: the client uses a configured endpoint, never a caller URL; it bounds data, rejects redirects, validates schema and matching normalized indicator identity, and returns an advisory without overwriting trusted local fields. The mock includes delayed and invalid responses for genuine failure demonstrations.
- Profiling: Assets aggregates three queries into one; Threats aggregates four into two and indexes recent-item ordering; Vulnerabilities aggregates four into one. Compare all samples, not only the fastest one. Peak RSS is a process measurement, not per-request allocation.
- Indexes: migration does not drop tables or change rows; query plans demonstrate use; selective reads improve but writes cost more. The Threats severity query still sorts its results.
- Status codes: distinguish malformed input, missing identity, insufficient permissions, missing resource, unexpected failure and a stopped dependency. Detailed exceptions stay in server logs; the client sees a generic 500.

## Human and team handoff

CREATES attendance remains unverified and outstanding; see `CREATES_HANDOFF.md`. Marc must understand/review the implementation and the AI-use disclosure. The instructor requires only one team Moodle submission, without a ZIP, before 4 December 2026 at 23:59 Asia/Beirut. Combine the three contributors’ sections into the team Word report, update the automatic TOC in Word, and use the required filename `Elie Medawar-Marc Bteich-Zoulfikar Shokor-Sprint2.docx`. Preserve the separate original Sprint I Word report. Include the names/repository text file and genuine Sprint I/Sprint II history images. Do not submit a report with missing-member placeholders.
