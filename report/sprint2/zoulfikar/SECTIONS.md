## 3. Sprint II Overview

I joined the team after Sprint I. In Sprint II I own three services that already existed: the **Notification and Alert Management Service** (port 5008, written by Elie in Sprint I), the **Incident Response Playbooks Service** (port 5009, written by Marc) and the **Security Reports Service** (port 5006, shared by Elie and Marc). I did not redevelop their Sprint I behaviour. I added the Sprint II engineering work around it, made one measured optimization in each service, and added three new professional features.

For each of my three services I implemented requirements 1–5:

- **Build automation**: a PyBuilder `build.py` and a `Makefile` with `install, build, test, coverage, profile, docker-build, docker-run, docker-logs, docker-stop, clean, package`.
- **Automated tests**: 301 pytest tests in total (Notifications 101, Playbooks 113, Reports 87). They run on a temporary SQLite database and with stubbed service-to-service calls, so they never touch `database/sidrms.db` and need no other service running.
- **Docker**: one image per service, built from the repository root, with no secrets inside. My three containers, plus a Mailpit mock SMTP provider, are added to the team's `docker-compose.yml`.
- **Profiling**: a repeatable workload per service through the real routes and database, with cProfile, line_profiler, memory_profiler and pytest-cov. I identified three optimization opportunities per service, implemented at least one, and measured before and after on the identical workload.
- **HTTP status codes**: 400, 401, 403, 404, 500 and 503 for each service, demonstrated with a Postman collection run by Newman against the Docker containers.

My three professional enhancements (requirement 6):

| Enhancement | Service | What it adds |
|---|---|---|
| Circuit Breaker Pattern | Reports | One breaker per source service (closed / open / half-open), failure threshold, timeout, last-good fallback, recovery, status and reset endpoints |
| Security Response Recommendation | Playbooks | `GET /playbooks/recommendations`: ranks playbooks and assigns a remediation priority (P1–P4) from incident category, severity, status and asset criticality, with the reason for every score |
| Third-Party Notification Provider | Notifications | Critical notifications are e-mailed through an SMTP provider (Mailpit in Compose). Every attempt is recorded as sent or failed and can be retried; credentials come only from `.env` |

**Where the evidence comes from.** The Docker, status-code and enhancement evidence was recorded on my own MacBook (macOS 26.6, Apple Silicon) with Docker Desktop 29.10.1 and Docker Compose 5.8.1, by `report/sprint2/zoulfikar/run_evidence.py`. Build, test, coverage and profiling evidence was recorded by `report/sprint2/zoulfikar/collect_build_evidence.py`, which runs the real Makefile targets from each service folder in a Linux environment with Python 3.13.18. Every screenshot is a capture of that recorded output (the raw transcripts are in `report/sprint2/zoulfikar/evidence/`). Passwords, tokens, the JWT secret, the service key and the SMTP password are replaced by `[REDACTED]`.

[[img:r3_preflight_01]]

The evidence run on my Mac used one local branch that merges Marc's Sprint II branch (not yet merged into main at the time), so that his three services also have Dockerfiles. The demo accounts (one per role), one Critical asset and two incidents were created inside the users container; their generated passwords exist only in the git-ignored `.local/` folder.

[[img:z_setup_accounts_01]]

## 4. PyBuilder and Makefile

Each of my services has its own `build.py` and `Makefile`, following the layout that Elie set for the team:

- **`build.py`**: the PyBuilder project. It sets the metadata (name `sidrms-<service>`, version 2.0.0, author, licence, URL), declares the runtime dependencies from the root `requirements.txt` and the build dependencies (pytest, pytest-cov), and stages only the service's own source files for packaging (no tests, profiling or build files). It also defines two custom tasks: `run_tests` (the pytest suite) and `coverage_check` (pytest with coverage). The default task list is `clean, run_tests, publish`, so a failing test stops the build and nothing is packaged.
- **`Makefile`**: repeatable shortcuts run from the service folder. `install` installs runtime and development dependencies; `build` runs PyBuilder (clean, tests, package); `test` runs pytest verbosely; `coverage` runs pytest with line coverage (terminal report and HTML in `target/htmlcov`); `profile` runs the profiling workload (`PHASE=before` or `PHASE=after`); `docker-build` and `docker-run` build and run the image alone (secrets from `.env`, data in the `sidrms-data` volume, port 600x→500x); `docker-logs` and `docker-stop` show logs and remove the container; `package` builds the source distribution; `clean` removes build output and caches. It uses the project's virtual environment when there is one, so the same command works on every machine.

The same targets were run for each service. The full output of every target is in `evidence/r1_<service>.txt`.

### Notifications

`make help` lists the targets. `make clean` removes `target/`, `build_src/` and caches; the listing after it shows only source files.

[[img:r1_notifications_01]]

[[img:r1_notifications_02]]

`make install` installs the dependencies from `requirements-dev.txt` (everything was already present, so pip only confirms it).

[[img:r1_notifications_03]]

`make build` runs PyBuilder: `clean`, then `run_tests` (all 101 tests pass), then `package` and `publish`, ending with **BUILD SUCCESSFUL**. `make package` runs PyBuilder again without the tests.

[[img:r1_notifications_04]]

[[img:r1_notifications_05]]

The generated files: the distribution folder in `target/dist`, the contents of the packaged `.tar.gz` (only the service's own modules, no tests) and the generated `setup.py` with the metadata and dependencies from `build.py`.

[[img:r1_notifications_06_p1]]

[[img:r1_notifications_06_p2]]

### Playbooks

The same targets for Playbooks: help, clean, install, build (113 tests pass before packaging), package and the generated distribution.

[[img:r1_playbooks_01]]

[[img:r1_playbooks_02]]

[[img:r1_playbooks_03]]

[[img:r1_playbooks_04]]

[[img:r1_playbooks_05]]

[[img:r1_playbooks_06_p1]]

[[img:r1_playbooks_06_p2]]

### Reports

The same targets for Reports (87 tests pass before packaging).

[[img:r1_reports_01]]

[[img:r1_reports_02]]

[[img:r1_reports_03]]

[[img:r1_reports_04]]

[[img:r1_reports_05]]

[[img:r1_reports_06_p1]]

[[img:r1_reports_06_p2]]

## 5. Pytest: Strategy, Test Cases and Execution

**Strategy.** Each service has `tests/conftest.py` with fixtures built on the team's `common/testing.py`:

- `app` creates the service on an empty temporary SQLite file (pytest's `tmp_path`), never `database/sidrms.db`. After each test the engine is disposed, so no connection is left open.
- `recorder` (`stub_clients`) replaces the service-to-service helpers. Audit logs are recorded in memory, and calls to other services are answered from a dictionary that each test fills in. A missing entry behaves exactly like a service that is down.
- `people` inserts real users, one per role, because notifications and playbooks reference `users.id`. They are hashed at bcrypt's minimum cost, since these tests never check passwords.
- `token_for` / `auth_header` mint JWTs for each role.

The tests cover unit-level business rules (calling the service classes directly, with `pytest.raises` for every expected error) and the HTTP layer (Flask test client: status codes, roles and the JSON error shape). They include success, failure and boundary cases. The command is `make test`, which runs `pytest services/<service>/tests -v` from the repository root.

### Notifications

101 passed, 0 failed, 0 skipped. Representative tests:

- **Validation**: every required field missing, unknown fields, non-integer `user_id` (including `True` and `"2"`), unknown recipient, case-sensitive enums. Boundaries: a title of exactly 150 characters is accepted and 151 is rejected; the message limit is 1000/1001.
- **Business rules**: owners read their own notifications; admins and auditors read any; another user gets `ForbiddenError` and the attempt is audit-logged as `UNAUTHORIZED_ACCESS`. Marking as read is idempotent (the second call changes nothing and logs nothing). Analysts' searches are limited to their own notifications.
- **HTTP**: 201/400/401/403/404/405, a malformed JSON body, an invalid service key, `/health` and `/ready`.
- **Optimization**: the faster list path returns exactly the same JSON as `Notification.to_dict()`; the indexes are created once, and the inbox query plan no longer sorts.
- **E-mail provider**: covered in section 11.

[[img:r2_notifications_01_p1]]

[[img:r2_notifications_01_p2]]

### Playbooks

113 passed, 0 failed, 0 skipped. Representative tests:

- **Positive 64-bit integers**: 1 and 2^63−1 are accepted. 0, −1, 2^63, `True`, `"1"`, `1.0` and `None` are rejected.
- **Assigned users**, checked through the Users service: unknown → 400, suspended → 400, Users service down → `APIError` with status 503.
- **The response-action workflow**: a new action is Pending with its first history entry. Steps cannot be skipped (Pending → Completed is rejected), an action needs an assignee before it can run, and Completed is final. A duplicate step number → `ConflictError` (409); the same step number in another playbook is allowed.
- **Safe deletion**: execution history is archived to the Logs service before deletion, and the cascade removes the actions. If Logs is down, the delete fails with 503 and the playbook and its actions are kept.
- **Optimization**: the list rows equal `to_dict()`, and opening a playbook with its actions issues exactly one SQL statement (a `JOIN`).
- **Recommendations**: covered in section 10.

[[img:r2_playbooks_01_p1]]

[[img:r2_playbooks_01_p2]]

### Reports

87 passed, 0 failed, 0 skipped. Reports has no tables of its own, so the source services' `/internal/stats` answers are stubbed with representative payloads in the exact shape each service returns. Representative tests:

- **Aggregation rules**: the summary combines four sources. The failed-login rate is 12/80 = 15.0%, and with 0 login attempts it is 0.0 rather than a division error.
- **Roles**: admin and auditor get 200 on all six reports; analyst and user get 403 (audit-logged); no token gets 401; an unknown report gets 404.
- **Outages**: each report whose source is required returns 503 with a clear message. The summary degrades instead, listing the missing source in `unavailable_sources`; it works even with all four sources down. A non-200 answer from a source is treated as unavailable.
- **Circuit breaker**: covered in section 9.

[[img:r2_reports_01_p1]]

[[img:r2_reports_01_p2]]

## 6. Docker: Images, Containers, Networking and Compose

**Dockerfiles.** `services/<service>/Dockerfile` follows the team convention:

- The build context is the repository root, so the shared `common/` and `models/` packages can be copied.
- The base image is `python:3.13-slim`. The dependencies are installed in their own layer, so that layer is cached when only code changes.
- Only `common/`, `models/` and the service's own folder are copied. Playbooks also copies `database/migrate.py`, because it upgrades older databases at start-up. Tests, profiling and build files are excluded by `.dockerignore`.
- The container runs as the unprivileged user `appuser` (uid 10001), has a `HEALTHCHECK` on `/health`, and listens on `0.0.0.0` (`HOST=0.0.0.0`).
- **No secret is in the image.** `JWT_SECRET`, `SERVICE_KEY`, `SMTP_USERNAME` and `SMTP_PASSWORD` come from `.env` at run time (`env_file: .env` in Compose).

**Compose.** In the team's `docker-compose.yml`:

- My containers are `reports` (host 6006 → 5006), `notifications` (6008 → 5008) and `playbooks` (6009 → 5009).
- All services share the `sidrms-net` bridge network and reach each other by service name (`USERS_URL=http://users:5001`, …).
- The SQLite database lives in the named volume `sidrms-data`, mounted at `/data`, so it survives container removal.
- I added the circuit-breaker settings to `reports` and the SMTP settings to `notifications`.
- I added the `mailpit` provider container. Its web inbox and API are on port 8025; its SMTP port 1025 is reachable only inside the network. It accepts only the credentials in `.env`.

### Images

Each of my images was built with `docker build -f services/<service>/Dockerfile -t sidrms-<service>:2.0 .`, and the services mine depend on were built with `docker compose build`. The image list shows all nine SIDRMS images.

[[img:r3_notifications_image_build_01]]

[[img:r3_playbooks_image_build_01]]

[[img:r3_reports_image_build_01]]

[[img:r3_compose_build_01]]

[[img:r3_compose_build_02]]

### Containers, status and port mapping

`docker compose up -d` starts every service, the `db-init` job (which creates the tables once), the threat feed and Mailpit. `docker compose ps`, taken one second after start, shows each container `Up` with its port mapping and its health check starting (the final status at the end of the run, in the Logs part below, shows every container `healthy`); and `docker compose port` / `docker ps` show the host → container mapping of my three containers.

[[img:r3_compose_up_01_p1]]

[[img:r3_compose_up_01_p2]]

[[img:r3_compose_up_02]]

[[img:r3_compose_up_03]]

### Network, persistent storage and secrets

All 11 containers are on `sidrms-net`. From inside the reports container each service name resolves to its container address, and the playbooks container reaches `http://users:5001/health` by name. The database file `sidrms.db` is in the `sidrms-data` volume at `/data`. The image environment (`docker image inspect`) contains no secret; inside the running container the four secrets are set, and only that fact is printed. Each image runs as `appuser`, with its health check.

[[img:r3_network_volume_secrets_01]]

[[img:r3_network_volume_secrets_02]]

[[img:r3_network_volume_secrets_03]]

[[img:r3_network_volume_secrets_04]]

### Stopping, restarting and persistence

The demo runs in five steps:

**Step 1.** A playbook is created.
**Step 2.** `docker compose stop playbooks` exits the container (code 143 = SIGTERM, a clean stop), and the port refuses connections.
**Step 3.** `docker compose start playbooks` brings the same container back, and the playbook is still there.
**Step 4.** The container is then removed (`docker compose rm -sf`) and recreated, getting a new container ID, and the playbook is *still* there, because the data is in the volume, not in the container.
**Step 5.** `docker compose restart reports` restarts Reports, which answers `/health` again.

[[img:r3_stop_restart_01]]

[[img:r3_stop_restart_02]]

[[img:r3_stop_restart_03]]

[[img:r3_stop_restart_04]]

[[img:r3_stop_restart_05]]

### Logs

`docker compose logs` for each of my containers shows Waitress serving the service on `0.0.0.0`. It also shows the server-side records of the 500 demonstrations and the circuit-breaker state changes from the later steps.

[[img:r3_logs_01]]

[[img:r3_logs_02]]

[[img:r3_logs_03]]

[[img:r3_logs_04]]

## 7. CPU, Line, Memory and Coverage Profiling

**Method (the same for all three services).** `services/<service>/profiling/run_profiles.py` builds the real service app on a private SQLite file, seeds it and runs a fixed workload through the real routes with the Flask test client. The team helper `common/profiling.py` then:

**Step 1.** times the workload 15 times and takes the median;
**Step 2.** runs it once under **cProfile**, once under **line_profiler** (chosen functions) and once under **memory_profiler**;
**Step 3.** appends a row to `profiling/results/summary.csv`.

**Before** ran on the unchanged Sprint I code, from a git worktree of `main` with only the workload script copied in. **After** ran the identical script on the optimized code (`make profile PHASE=after`). Coverage comes from `make coverage` (pytest-cov).

**About the numbers.** The environment was a shared virtual machine with 2 vCPUs, Python 3.13.18. Wall-clock times there are noisy: repeated runs of the same code differed by up to about 30%. I therefore report the 15-run median *and* the total number of function calls from cProfile, which does not depend on timing noise. I only claim an improvement where both agree.

### Notifications

**Workload.** 60 users with 50 notifications each (3,000 rows). Each run sends 60 inbox reads, 60 unread-inbox reads, 60 single reads and 20 `search?severity=Critical` (admin) requests. Audit logging is stubbed.

**Coverage.** 96% of the service code (308 statements, 12 missed). The misses are `app.py`, the entry point that only runs in a real process (it is exercised by the Docker run), and three defensive lines.

[[img:r4_notifications_01]]

**What the profilers showed (before).** cProfile: 848,018 function calls. The search route took about 17 ms per request (0.336 s for 20), because each search returns 750 rows. Most of the time went to SQLAlchemy building one ORM object per row (`loading._instance`, 20,060 calls) and then to `Notification.to_dict()` (20,060 calls), only to throw the objects away. line_profiler confirms it: `_list_response` spends 100% of its time in the `[n.to_dict() for n in notifications]` line, and the `order_by(...).all()` line is 88–98% of `for_user`/`search`. memory_profiler shows a 73.1 MiB peak.

[[img:r4_notifications_before_cprofile]]

[[img:r4_notifications_before_line_profile_p1]]

[[img:r4_notifications_before_line_profile_p2]]

[[img:r4_notifications_before_memory]]

`EXPLAIN QUERY PLAN` on the Sprint I schema shows the two queries behind this: the inbox uses the `user_id` index and then a `TEMP B-TREE FOR ORDER BY` (an extra sort), and the severity search does a full `SCAN` plus a sort.

[[img:r4_notifications_query_plans_01]]

**Three optimization opportunities**

**Step 1.** **ORM materialization for read-only lists** (implemented). The list endpoints now select only the columns they need and build the response dictionaries directly (`NotificationService._rows`), with the same keys, order and formatting as `to_dict()`. A test checks that the output is identical.
**Step 2.** **Query plans** (implemented). Composite indexes `(user_id, created_at, id)` and `(severity, created_at, id)` match the filter and then the sort order, so SQLite reads the rows already sorted. They are created in place with `CREATE INDEX IF NOT EXISTS` when the service starts (no table rebuilt, safe to repeat).
**Step 3.** **Unbounded search results** (not implemented). A severity search returns every matching row; pagination (`limit`/`offset`) would bound response size and memory. It changes the API contract, so I recommend it as future work.

The after plans: the inbox uses `ix_notifications_user_created` with no temporary sort, and the severity search uses `ix_notifications_severity_created` instead of scanning the table.

[[img:r4_notifications_query_plans_02]]

**After.** 394,478 function calls (−53%). line_profiler: `search` dropped from 502 ms to 176 ms and `_list_response` from 418 ms to 52 ms. `to_dict` now runs only for the single-notification endpoint (2 ms). The new `_rows` costs 360 ms in total, about half of what `to_dict` plus row loading cost before.

[[img:r4_notifications_02]]

[[img:r4_notifications_03]]

[[img:r4_notifications_after_cprofile]]

[[img:r4_notifications_after_line_profile_p1]]

[[img:r4_notifications_after_line_profile_p2]]

[[img:r4_notifications_after_memory]]

| Measure (same workload) | Before | After | Change |
|---|---|---|---|
| Median of 15 runs | 387.0 ms | 339.5 ms | −12% |
| Function calls (cProfile) | 848,018 | 394,478 | −53% |
| Peak memory | 73.1 MiB | 74.8 MiB | +1.7 MiB (not an improvement; within run-to-run variation) |

[[img:r4_notifications_04]]

**Result.** The CPU work clearly fell: half the function calls, and the search path is three times faster in line_profiler. The wall-clock median fell 12% in this final run; my earlier runs of the same comparison gave 21–33%, which is the noise described above. Memory did not improve, and I do not claim it did: the rows are now dictionaries instead of ORM objects plus dictionaries, but the peak is dominated by the interpreter and libraries.

### Playbooks

**Workload.** 120 playbooks across every category and severity, each with 6 actions carrying a 3-event execution history. Each run sends 30 `GET /playbooks` (as an analyst) and 120 `GET /playbooks/<id>`. Audit logging is stubbed.

**Coverage.** Of the service code, 95% (272 statements, 14 missed). The report printed by `make coverage` shows 74% because it also counts Marc's Sprint I `test_integration.py`, which sits in the service folder and runs with `unittest` against live services, so pytest-cov sees it as 0%. Excluding that test module, 258 of 272 statements are covered. The misses are `app.py` and `fetch_incident`, the real HTTP call to Incidents, which is stubbed in unit tests and exercised by the Docker demo in section 10.

[[img:r4_playbooks_01]]

**Before.** 359,252 function calls. Opening a playbook ran two SQL statements: the primary-key query, then a lazy load of its actions (`strategies._emit_lazyload`, 120 calls). line_profiler shows `Playbook.to_dict` spending 80% of its time on the line that touches `self.actions`, which triggers that lazy load. The catalogue (`list_all`) built 120 ORM objects per request just to serialize them.

[[img:r4_playbooks_before_cprofile]]

[[img:r4_playbooks_before_line_profile]]

[[img:r4_playbooks_before_memory]]

**Three optimization opportunities**

**Step 1.** **Catalogue materialization** (implemented). `list_all` selects the columns and builds the same dictionaries as `to_dict()`; a test checks they are equal.
**Step 2.** **Lazy load when opening a playbook** (implemented). `PlaybookService.get(..., with_actions=True)` loads the playbook and its ordered actions in one `LEFT OUTER JOIN` (`joinedload`). A test counts the SQL statements: exactly one.
**Step 3.** **Growing execution history** (not implemented). Each action's JSON history is returned in full on every read and grows with every update; returning only the latest events, with the full history on request, would bound response size.

[[img:r4_playbooks_query_count_01]]

**After.** 277,202 function calls (−23%). line_profiler: `list_all` dropped from 193 ms to 54 ms, the single-playbook route from 414 ms to 250 ms, and `Playbook.to_dict` from 271 ms to 13 ms. The loading now happens inside `PlaybookService.get` (164 → 214 ms), as one joined query.

[[img:r4_playbooks_02]]

[[img:r4_playbooks_03]]

[[img:r4_playbooks_after_cprofile]]

[[img:r4_playbooks_after_line_profile]]

[[img:r4_playbooks_after_memory]]

| Measure (same workload) | Before | After | Change |
|---|---|---|---|
| Median of 15 runs | 199.0 ms | 165.4 ms | −17% |
| Function calls (cProfile) | 359,252 | 277,202 | −23% |
| Peak memory | 70.8 MiB | 70.9 MiB | no change |

[[img:r4_playbooks_04]]

**Result.** Both measures improved. Most of the gain comes from optimization 1. The join in optimization 2 halves the number of SQL statements, but SQLite runs inside the process, so a saved round trip is cheap. It would matter more with a client-server database, and I do not claim more than the measurements show.

### Reports

**Workload.** Reports has no tables: every report is built from other services' `/internal/stats` over HTTP. So nothing is stubbed. The six real source services (Users, Assets, Incidents, Threats, Logs, Vulnerabilities) are started from their own code as **six separate processes** with Waitress, as in deployment. They share a private database seeded with the team's laboratory data, and Reports runs in the profiling process. Each run is 20 rounds of the six reports as an auditor: 120 requests and 180 service-to-service HTTP calls.

**Coverage.** Of the service code, 97% (276 statements, 8 missed: `app.py`). The report printed by `make coverage` shows 87% because it also counts Marc's Sprint I `test_integration_b.py` (a live-services test module).

[[img:r4_reports_01]]

**Before.** 420,960 function calls. cProfile shows almost all the time in `fetch_service` waiting on the sources' answers. line_profiler on the summary report shows its four `collect(...)` lines running **one after another**: 4.8 + 6.1 + 7.5 + 6.2 ms, so the summary waits for the sum of the four sources.

[[img:r4_reports_before_cprofile]]

[[img:r4_reports_before_line_profile_p1]]

[[img:r4_reports_before_line_profile_p2]]

[[img:r4_reports_before_memory]]

**Three optimization opportunities**

**Step 1.** **Sequential source calls** (implemented). The summary now fetches its four sources concurrently on a small, long-lived thread pool, whose threads keep their HTTP keep-alive sessions. It waits for the slowest source instead of the sum.
**Step 2.** **Repeated waits on a failing source** (implemented as Enhancement 1). Without protection, every report waits the full 2 s timeout for a dead source, again and again. The circuit breaker answers immediately once a source is known to be down.
**Step 3.** **Statistics that change slowly** (not implemented). A short-lived cache of each source's stats (a few seconds) would remove most HTTP calls under load. I kept reports real-time; caching is Marc's enhancement in Assets and Threats.

[[img:r4_reports_02]]

[[img:r4_reports_03]]

[[img:r4_reports_after_cprofile]]

[[img:r4_reports_after_line_profile]]

[[img:r4_reports_after_memory]]

| Measure (same workload) | Before | After | Change |
|---|---|---|---|
| Median of 15 runs | 861.3 ms | 776.6 ms | −10% |
| Summary report (line_profiler, 20 calls) | 492 ms (24.6 ms each) | 385 ms (19.2 ms each) | −22% |
| Function calls (cProfile) | 420,960 | 429,635 | +2% |
| Peak memory | 72.6 MiB | 73.7 MiB | +1.1 MiB |

[[img:r4_reports_04]]

**Result.** The summary report is 22% faster, and the whole workload is 10% faster; only the summary calls several sources, so only it can gain. Reports does slightly *more* work (+2% function calls, +1.1 MiB): the thread pool and the circuit-breaker bookkeeping cost a little, and they save waiting time, not CPU. With 2 vCPUs, and sources that answer in about 5 ms, the gain is modest. It grows with slower sources, because the summary waits for the slowest source rather than the total.

An honest note on method: my first measurement made Reports *slower*, because I had started the six source services as threads inside the profiling process. They then shared one Python interpreter lock with Reports, so the concurrent calls could not overlap. Running them as separate processes, as they run in Docker, fixed the measurement. The numbers above are from that corrected workload, for both before and after.

## 8. HTTP Status Codes and Error Handling

All my endpoints return the team's uniform error body `{"status": "error", "message": "..."}` with the matching status code. Validation errors raise `ValidationError` (400); a missing or invalid token or service key raises `AuthError` (401); a valid token with the wrong role raises `ForbiddenError` (403) and is audit-logged; unknown records or URLs give 404. A required dependency that cannot be reached gives 503, and anything unexpected is caught by the generic handler and returned as 500 `Internal server error`.

**How unexpected errors are handled.** The generic handler in `common/errors.py` rolls back the database session, logs the full stack trace **on the server only** (`app.logger.exception`), and returns just `"Internal server error"`. No exception text, file path, SQL or library version reaches the client. Every 500 test in the collection also asserts that the body contains no `Traceback`, `File "`, `sqlite3`, `Exception`, `RuntimeError` or `/app/`. For the demonstration, a deliberate error is raised only when the container runs with `FAULT_INJECTION=1` and the request carries `X-Fault-Inject: 500`; that switch is off by default.

**How it was demonstrated.** `postman/sprint2_zoulfikar_status_codes.postman_collection.json`, generated by `postman/build_sprint2_zoulfikar.py`, was run with Newman, Postman's command-line runner, against the Docker containers. My Mac has no Node.js, so Newman ran in its official `postman/newman` Docker image, which reaches the host's published ports through `host.docker.internal`. Folder A ran with every service up (20 requests, 58 assertions, 0 failed). Folder B ran after the script stopped Users, Incidents and Mailpit (6 requests, 20 assertions, 0 failed).

[[img:r5_newman_run_01]]

[[img:r5_newman_run_02]]

[[img:r5_newman_run_03]]

[[img:r5_newman_run_04]]

### Notifications

- **400**: the severity `Urgent` is not one of the four allowed values.
- **401**: no `Authorization` header.
- **403**: an analyst tries to create a notification; only admins and other services, with the service key, may.
- **404**: notification 999999 does not exist.
- **500**: the deliberate fault; the client sees only the generic message.
- **503**: the e-mail provider (Mailpit) is stopped and an admin retries the e-mail delivery. The notification itself was still created (201, first card in folder B): in-app delivery never depends on the provider. The failed attempt is recorded.

[[img:r5_newman_A_06]]

[[img:r5_newman_A_07]]

[[img:r5_newman_A_08]]

[[img:r5_newman_A_09]]

[[img:r5_newman_A_10]]

[[img:r5_newman_B_01]]

[[img:r5_newman_B_02]]

### Playbooks

- **400**: `Ransomware` is not an incident category.
- **401**: no token.
- **403**: a regular user tries to read the playbooks (admins, analysts and auditors only).
- **404**: playbook 999999.
- **500**: the deliberate fault.
- **503**: an analyst adds an action assigned to a user while the Users service, which must confirm that the user exists and is Active, is stopped. `/ready` also returns 503 and names the dependencies that are down.

[[img:r5_newman_A_11]]

[[img:r5_newman_A_12]]

[[img:r5_newman_A_13]]

[[img:r5_newman_A_14]]

[[img:r5_newman_A_15]]

[[img:r5_newman_B_03]]

[[img:r5_newman_B_04]]

### Reports

- **400**: an admin asks to reset the circuit breaker of `payroll`, which is not a source service.
- **401**: no token.
- **403**: an analyst asks for a report (admins and auditors only).
- **404**: there is no `payroll` report.
- **500**: the deliberate fault.
- **503**: the incident report while the Incidents service is stopped. Reports was restarted just before, so no remembered answer could be used as a fallback. `/ready` also returns 503 and lists the sources that are down.

[[img:r5_newman_A_16]]

[[img:r5_newman_A_17]]

[[img:r5_newman_A_18]]

[[img:r5_newman_A_19]]

[[img:r5_newman_A_20]]

[[img:r5_newman_B_05]]

[[img:r5_newman_B_06]]

**The difference between the codes.** 400 = the request itself is wrong (fix the input). 401 = the caller is not authenticated (log in). 403 = authenticated, but this role may not do this (retrying will not help). 404 = the URL is fine but that record or endpoint does not exist. 500 = a bug or unexpected failure on our side, with details only in the server log. 503 = the request is valid, but something the service needs is temporarily down (retry later).

On the server side, the container logs show what the clients did not see: the `Unhandled error` entries with the `RuntimeError` stack trace for each 500.

[[img:r5_server_logs_01]]

## 9. Professional Enhancement 1 – Circuit Breaker Pattern (Zoulfikar Shokor)

**Owner:** Zoulfikar Shokor. **Target service:** Security Reports (calls to the six source services' `/internal/stats`).

**Problem.** Every report depends on other services over HTTP. If a source hangs, each report request waits the full HTTP timeout (2 s), again and again, and a summary that calls four sources could wait 8 s.

**Design** (`services/reports/circuit_breaker.py`). There is one thread-safe breaker per source service, created on first use:

- **Closed** (normal). Calls go through. Each failure counts; a failure is unreachable, a timeout or HTTP 5xx. A success resets the count. A 4xx is *not* a failure, because the source answered, so it does not trip the breaker.
- **Open.** After `CB_FAILURE_THRESHOLD` consecutive failures (default 3) the breaker opens. Calls are **not sent**; the breaker answers at once.
- **Half-open.** After `CB_RECOVERY_TIMEOUT` seconds (default 20) the next call is a single trial; other requests still get the fallback meanwhile. Success → closed; failure → open again for a full timeout.
- **Timeout.** Each call uses the shared `HTTP_TIMEOUT` (2 s).
- **Fallback.** The last good answer from that source, if it is younger than `CB_FALLBACK_MAX_AGE` (default 300 s), is returned and labelled in the report as `stale_sources: {as_of, age_seconds, circuit}`. Without a recent answer, an optional source is listed in `unavailable_sources`. A required one gives **503** with a `Retry-After` header and the message `circuit open, next retry in N s`.
- **Operations.** `GET /reports/circuit-breakers` (admin, auditor) shows each breaker's state, failure count, counters (calls, successes, failures, short-circuited, fallbacks), last success and its last 20 transitions. `POST /reports/circuit-breakers/reset` (admin, optionally `{"service": "<name>"}`) closes breakers and is audit-logged. Every state change is also written to the container log.

**Implementation.** `ReportBuilder.collect` sends each source call through `BREAKERS.get(source).call(...)`. The summary uses `collect_many`, which fetches its four sources concurrently, each through its own breaker. The settings are validated at start-up; for example, a threshold of 0 is refused. 39 tests use a fake clock, so "wait 20 seconds" is instant, and cover every transition, the single trial, the fallback age limit, the settings and the HTTP behaviour.

**Demonstration** (Docker, my Mac). To simulate a hanging source, I used `docker compose pause`: the container is frozen, so connections are accepted but never answered. That is exactly the timeout case.

**Step 1.** Reports is restarted, so every breaker is new. The incident report is answered live, and that answer is remembered.

[[img:e1_circuit_breaker_01]]

[[img:e1_circuit_breaker_02]]

**Step 2.** Incidents is frozen. Each request waits the 2 s timeout (about 2,010 ms) and is served from the fallback, labelled stale. After the third consecutive failure the breaker is **open**. The next request takes **4 ms**, because Incidents is not contacted at all, and the status endpoint shows `open` with its counters.

[[img:e1_circuit_breaker_03_p1]]

[[img:e1_circuit_breaker_03_p2]]

[[img:e1_circuit_breaker_04_p1]]

[[img:e1_circuit_breaker_04_p2]]

**Step 3.** Vulnerabilities had never answered, so there is no fallback. Three 503s each wait about 2 s; then the breaker opens and the 503 comes back in **4 ms** with `Retry-After: 20`. Meanwhile the summary report still works, with Incidents served from the fallback.

[[img:e1_circuit_breaker_05]]

[[img:e1_circuit_breaker_06]]

**Step 4.** After 20 s the breaker is **half-open**. The single trial call fails (the service is still frozen), so the breaker goes back to **open**.

[[img:e1_circuit_breaker_07]]

**Step 5.** Both services are resumed. After the recovery timeout the trial succeeds and each breaker **closes**. The final status shows every transition (closed → open → half-open → open → half-open → closed for Vulnerabilities). An admin can reset a breaker, and the container log has every state change.

[[img:e1_circuit_breaker_08_p1]]

[[img:e1_circuit_breaker_08_p2]]

[[img:e1_circuit_breaker_09_p1]]

[[img:e1_circuit_breaker_09_p2]]

[[img:e1_circuit_breaker_10]]

[[img:e1_circuit_breaker_11]]

**Results.** While a source is down, requests that hit an open breaker are answered in 3–4 ms instead of about 2,000 ms, and reports that can do without that source keep working. Recovery is automatic.

**Limitations.** Breaker state is in memory, per Reports process, so several Reports instances would each learn about an outage separately, and a restart forgets the last good answers. A shared store such as Redis would fix both. The fallback can be up to 5 minutes old; it is always labelled, but it is still old data.

## 10. Professional Enhancement 2 – Security Response Recommendation (Zoulfikar Shokor)

**Owner:** Zoulfikar Shokor. **Target service:** Incident Response Playbooks (data from Incidents and Assets).

**Purpose.** When an incident arrives, the analyst needs to know how urgently to respond and which playbook to run. `GET /playbooks/recommendations` answers both, and explains why.

**Requests.**

- `?incident_id=<id>[&limit=3]` reads the incident from the Incidents service with the **caller's own token**, so the Incidents service's access rules decide who may see which incident: an analyst only gets recommendations for incidents assigned to them. If the incident has an asset, its criticality is read from the Assets service (`/internal/assets/<id>`, with the service key).
- `?category=<c>&severity=<s>[&asset_criticality=<a>]` gives the same answer without an incident.

Allowed roles: admin, analyst and auditor, the same as for reading playbooks.

**Rules** (deterministic; every result lists its reasons):

| Remediation priority | Rule |
|---|---|
| Score | severity weight (Low 1, Medium 2, High 3, Critical 4) + asset criticality bonus (Critical +2, High +1, otherwise 0) |
| P1 – respond within 1 h | score ≥ 5 (e.g. Critical incident on a High or Critical asset) |
| P2 – 4 h | score 4 |
| P3 – 24 h | score 3 |
| P4 – 72 h | score ≤ 2, or the incident is already Resolved/Closed (no response deadline) |

| Playbook match | Points |
|---|---|
| Written for the incident's category / generic "Other" playbook (other categories are excluded) | +10 / +2 |
| Same severity / one level apart / two levels apart | +5 / +3 / +1 |
| Has at least one response step (a playbook without steps is listed but flagged) | +1 |

The results are ranked by score, then by number of steps, then by id, and the first `limit` (1–10, default 3) are returned. The candidate playbooks and their step counts come from one SQL query.

**Failure handling.**

- An unknown incident gives 404 and an incident the caller may not see gives 403; both come from the Incidents service.
- If the Incidents service is down: 503.
- If the Assets service is down: the recommendation still works without the bonus, and `notes` say so.
- Bad parameters give 400: both modes at once, a non-numeric or out-of-range `incident_id`, unknown enums, a `limit` outside 1..10, or an unknown parameter.

52 tests cover the whole priority matrix, the ranking, the access forwarding, every failure and every validation rule.

**Demonstration** (Docker, my Mac). Six playbooks with their response steps are created through the API. The ransomware incident (Critical, on the Critical file server, assigned to the analyst) gets **P1 – respond within 1 h**, with "Ransomware containment" ranked first (16 points) and the reasons listed.

[[img:e2_recommendations_01_p1]]

[[img:e2_recommendations_01_p2]]

[[img:e2_recommendations_02_p1]]

[[img:e2_recommendations_02_p2]]

The same analyst asking about the phishing incident, which is not assigned to them, gets **403** from the Incidents service's own rules. An auditor can see it: it has no asset, so the notes explain there is no bonus, and Medium gives P4. By criteria, Data Leakage has no dedicated playbook, so the generic one is suggested.

[[img:e2_recommendations_03]]

[[img:e2_recommendations_04]]

[[img:e2_recommendations_05]]

Invalid requests and roles: unknown incident 404; `incident_id=abc` 400; both modes 400; regular user 403.

[[img:e2_recommendations_06]]

With the Assets container stopped, the answer degrades: P2 instead of P1, with a note. With the Incidents container stopped, it gives 503.

[[img:e2_recommendations_07]]

[[img:e2_recommendations_08]]

**Limitations.** The rules are fixed weights that I chose; they are not learned from past incidents, and they do not yet use related threat indicators or open vulnerabilities on the asset. Weights stored as configuration, and the vulnerability count of the asset as another bonus, would be the next steps.

## 11. Professional Enhancement 3 – Third-Party Notification Provider (Zoulfikar Shokor)

**Owner:** Zoulfikar Shokor. **Target service:** Notification and Alert Management (provider: Mailpit, a local mock SMTP server).

**Design.**

- **Delivery.** When a notification at or above `EMAIL_ALERT_MIN_SEVERITY` (default Critical) is created, by an admin or by another service such as Incidents or Threats, it is also e-mailed to its recipient through an SMTP provider (`services/notifications/provider.py`). The e-mail has the subject `[SIDRMS Critical] <title>`, a `Message-ID` and an `X-SIDRMS-Notification-Id` header.
- **Delivery status.** Each attempt is a row in the new `notification_deliveries` table: status `sent` or `failed`, attempt number, recipient, provider message id and a safe error reason. The `POST` response includes `email_delivery`.
- **Failure handling.** If the provider is down, the notification is **still created**, because in-app delivery never depends on the provider. The attempt is recorded as failed and audit-logged (`EMAIL_DELIVERY_FAILED`). Error reasons are short and never contain host names or credentials. Connection refused, timeout, rejected credentials and refused recipients are told apart.
- **Endpoints.**
  - `POST /notifications/<id>/deliveries` (admin): retry. Returns 201 sent; 503 if the provider is still down (and that attempt is recorded); 409 if it was already delivered; 400 if the notification is below the threshold.
  - `GET /notifications/<id>/deliveries` (admin, auditor): the attempt history.
  - `GET /notifications/deliveries?status=failed`: what still needs retrying.
- **Secure credential configuration.** `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_STARTTLS` and `SMTP_FROM` are read from the environment (`.env`, which is git-ignored), never from code or the image. The provider logs in only when a username is set, and upgrades to TLS first when `SMTP_STARTTLS=1` (for a real relay). The settings object never prints the password (`password='***'`). In Compose, Mailpit is configured with the same `.env` credentials (`MP_SMTP_AUTH`), so it **really checks them**.
- **Tests.** 27 tests with a fake SMTP server cover sending, STARTTLS and login order, every failure type, the retry rules, the history, the roles, the threshold and the secrecy of the password. An autouse fixture guarantees that no test can reach a real SMTP server.

I used Mailpit rather than MailHog because MailHog only publishes an amd64 image, and my Mac is Apple Silicon. Mailpit is a maintained equivalent with the same purpose (SMTP on 1025, web inbox and API on 8025).

**Demonstration** (Docker, my Mac).

**Step 1.** Secure configuration: the image contains no SMTP setting; in the running container `SMTP_HOST=mailpit` and the password is set (only that fact is shown). `git grep` finds no file in the repository containing the password.

[[img:e3_notification_provider_01]]

**Step 2.** A High notification is not e-mailed (`not_required`). A Critical one is delivered (`sent`, attempt 1), and it appears in Mailpit's inbox with its subject, recipient and `X-Sidrms-Notification-Id` header.

[[img:e3_notification_provider_02]]

[[img:e3_notification_provider_03]]

[[img:e3_notification_provider_04]]

**Step 3.** With Mailpit stopped, a Critical notification is still created (201), its e-mail is recorded as `failed` (the provider name no longer resolves), and it appears in the failed-deliveries list. A retry gives **503** and records attempt 2.

[[img:e3_notification_provider_05_p1]]

[[img:e3_notification_provider_05_p2]]

[[img:e3_notification_provider_06]]

**Step 4.** With Mailpit started again, the retry is delivered (attempt 3), and the history shows failed, failed, sent. Retrying a delivered notification gives 409, an analyst trying to retry gets 403, and an unknown notification gives 404.

[[img:e3_notification_provider_07_p1]]

[[img:e3_notification_provider_07_p2]]

[[img:e3_notification_provider_08]]

**Step 5.** Mailpit checks the credentials: with a wrong `SMTP_PASSWORD` the provider rejects the login ("provider rejected the SMTP credentials"); with the `.env` password the same check is sent.

[[img:e3_notification_provider_09]]

**Credential replacement.**

**Step 1.** Generate a new password.
**Step 2.** Put it in `SMTP_PASSWORD` in `.env`. In Compose, Mailpit reads the same value.
**Step 3.** Run `docker compose up -d notifications mailpit`, which recreates the two containers with the new environment.

No image is rebuilt and no code changes.

**Limitations.** Sending is synchronous, with a 3 s timeout, during the request that creates the notification: an unresponsive provider delays that request by up to 3 s. A message queue with background retries (exponential back-off) would remove the delay, and would also retry without an admin. Mailpit is a mock: real delivery needs a relay with STARTTLS, which the code supports, and real credentials.

## 12. Limitations and Lessons Learned

**Limitations.**

- In-memory state is per process: circuit-breaker states and last good answers, and (from the team's common code) the rate-limit counters. Several instances of a service would each have their own; a shared store such as Redis would be needed to scale out.
- E-mail delivery is synchronous; a queue with background retries would be better under provider outages.
- SQLite is shared by every container through one volume. That is fine for this project, but it serializes writes; a server database such as PostgreSQL would be needed for real load.
- Profiling ran on a shared 2-vCPU virtual machine, where timings vary by up to about 30% between identical runs. I relied on function-call counts and line-level timings as well as medians, and did not claim improvements those did not support (memory did not improve).
- Search results and execution histories are unbounded (see the opportunities I did not implement in section 7).
- Build, test and profiling evidence was recorded in a Linux build environment. The Docker, status-code and enhancement evidence was recorded on my Mac.
- The circuit breaker deliberately changes one Sprint I behaviour: when a source service goes down shortly after a successful call, Reports now answers with the last good data (marked stale) instead of 503. The Sprint I integration test `services/reports/test_integration_b.py` still expects 503 at that point, so that one assertion fails; it was left unchanged because Sprint I work must not be modified. A 503 is still returned when no recent answer exists (see section 9), and the new pytest suite covers both cases.

**Lessons learned.**

- **Measure the real deployment shape.** My first Reports profile showed the concurrency change making things *slower*. The cause was the workload, not the code: in-process "services" share Python's interpreter lock. Running the sources as separate processes, as in Docker, gave the correct picture.
- **A timeout is the expensive failure, not a refused connection.** Pausing a container (instead of stopping it) reproduced a hanging service and showed why a circuit breaker matters: about 2,000 ms per call before it opens, 4 ms after.
- **Degrading is often better than failing.** A summary without one source, or a recommendation without asset criticality, is still useful if it says what is missing.
- **Keeping secrets out of images and logs takes deliberate effort** at every step: `env_file`, redacted settings objects, safe error messages and redacted evidence.
- **Reading someone else's code first pays off.** I extended Elie's and Marc's Sprint I code with small, clearly marked changes instead of rewriting it, and kept their tests and behaviour intact.

## 13. References

**Libraries and tools.** Python 3.13, Flask 3.1, Flask-SQLAlchemy 3.1 / SQLAlchemy 2.0, PyJWT, bcrypt, requests, python-dotenv, Waitress (WSGI server); pytest 8.4 and pytest-cov 7.0 / coverage.py 7.18; cProfile and pstats (standard library), line_profiler 5.1, memory_profiler 0.61; PyBuilder 0.13; GNU Make; Docker Desktop 29.10 and Docker Compose 5.8; the `python:3.13-slim` image; Mailpit (`axllent/mailpit`) as the mock SMTP provider; Postman collection format v2.1 and Newman 6 (`postman/newman` image); `smtplib` and `email` (standard library) for SMTP; Playwright with Chrome to turn the recorded output into captioned images; aiosmtpd, only for a local dry run of the evidence script (not part of the project).

**Documentation.** Flask documentation (application factories, error handlers); SQLAlchemy 2.0 documentation (relationship loading: lazy vs `joinedload`; `Query.with_entities`); SQLite documentation for `EXPLAIN QUERY PLAN` and `CREATE INDEX IF NOT EXISTS`; Docker documentation (Dockerfile reference, `HEALTHCHECK`, Compose `env_file`, named volumes, `docker compose pause`); Mailpit documentation (`MP_SMTP_AUTH`, `MP_SMTP_AUTH_ALLOW_INSECURE`, REST API); Postman and Newman documentation; Python `smtplib` documentation; M. Fowler, "CircuitBreaker" (martinfowler.com) and M. Nygard, *Release It!*, for the circuit-breaker states.

**Team code reused.** Elie Medawar's `common/` package (`testing.py`, `health.py`, `profiling.py`, `errors.py`, `clients.py`), the Users Makefile, `build.py` and Dockerfile as the template for mine, the Newman runner, and the Sprint II report builder. Marc Bteich's Playbooks and Reports Sprint I code and his Sprint II Dockerfiles for Assets, Threats and Vulnerabilities, used in the Compose run.

**Use of AI.** I used an AI assistant (Anthropic's Claude) during Sprint II: to read and explain the existing code of my three services, to draft code, tests and scripts, to run the build, tests and profiling, and to draft this report. The Docker, status-code and enhancement evidence was produced by running the scripts on my own computer. I reviewed the work, can explain every part of it, and every figure and screenshot in this report comes from actual recorded output, not from the assistant.
