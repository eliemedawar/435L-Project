## 3. Sprint II Overview

Marc Bteich owns the Sprint II engineering additions to Assets (5002), Threats (5004) and Vulnerabilities (5007). The three professional enhancements are a validated external mock threat feed, a bounded Assets TTL cache, and non-destructive database indexing across these services. This report documents execution on 3 December 2026; fixture indicators and findings are synthetic laboratory data.

The official PDF and instructor clarification take priority. No duplicate Sprint II project or service copies were created. The team plan file was absent locally and from remote branches, so the implementation follows the existing common/testing.py, common/profiling.py, service build files and Compose conventions. Elie’s common infrastructure and teammates’ service files were left unchanged. Root Compose edits are confined to Marc’s entries and the added mock feed.

Publication follows the verified PR-to-main workflow on the separate s2/marc-engineering branch; the working branch remains sprint2. The verified sprint1-final tag was published without overwriting an existing tag. Neither main nor any teammate/shared branch was pushed or merged.

Git fetch completed after allowing the slow object download to finish. The last Sprint I commit is e639228053fa6588ca9091fca1b3defeaa5c1a18: it includes Marc’s merged b/integration work and is the direct parent of the first Sprint II commit f7eaf056. The annotated sprint1-final tag preserves it. The local sprint2 branch was created at that tag and fast-forwarded to verified origin/main, preserving Elie’s existing Sprint II commits before Marc’s changes.

![Marc Bteich – All three services – Git history – git sprint1](img/git_sprint1.png)

![Marc Bteich – All three services – Git history – git history](img/git_history.png)

![Marc Bteich – All three services – Git history – Actual GitHub sprint1 history](img/github_sprint1_history.png)

![Marc Bteich – All three services – Git history – Actual GitHub sprint2 history](img/github_sprint2_history.png)

Evidence policy: the PNGs are browser screenshots of actual execution records or actual GitHub history pages. They are not pictures of source code or imitations of the Postman desktop application. Newman executed the Postman collection; every HTTP figure shows the real request, body and status. Full logs/JSON, tool outputs and provenance are retained in evidence/; long log captures explicitly identify omitted lines.

## 4. PyBuilder and Makefile

Each build.py identifies sidrms-<service> version 2.0.0, Marc Bteich as author, runtime dependencies from requirements.txt and pytest build dependencies. Custom run_tests and coverage_check tasks invoke pytest on the owned service’s tests. Source archives are generated under services/<service>/target/dist. These archives contain the service component and require the repository’s common/ and models/ packages; the Docker image is the complete runnable deployment artifact. PyBuilder uses --no-venvs inside the already isolated project .venv. Its generic warning is retained; coverage is measured by a separate pytest-cov process.

| Target | Purpose |
|---|---|
| install | Install the established requirements-dev.txt dependencies |
| build | PyBuilder clean, pytest and source distribution |
| test | Verbose isolated pytest suite |
| coverage | Terminal missing-line report and generated HTML |
| profile | Repeatable service workload under all three profilers |
| docker-build | Root-context image build |
| docker-run | Standalone container; configurable network, volume and host port |
| clean | Remove service-local build outputs and bytecode caches |
| package | PyBuilder source archive without rerunning tests |

### Assets

Commands ran from services/assets: make install, make clean, make build, make test, make package, make coverage and make profile. Build success means the actual pytest task and PyBuilder packaging completed with exit code 0. Generated artifacts were inspected and their archive contents and hashes recorded; configurations remain in the existing service directory.

![Marc Bteich – Assets – Requirement 1 – make install](img/assets_install.png)

![Marc Bteich – Assets – Requirement 1 – make clean](img/assets_clean.png)

![Marc Bteich – Assets – Requirement 1 – make build](img/assets_build.png)

![Marc Bteich – Assets – Requirement 1 – make package](img/assets_package.png)

### Threats

Commands ran from services/threats: make install, make clean, make build, make test, make package, make coverage and make profile. Build success means the actual pytest task and PyBuilder packaging completed with exit code 0. Generated artifacts were inspected and their archive contents and hashes recorded; configurations remain in the existing service directory.

![Marc Bteich – Threats – Requirement 1 – make install](img/threats_install.png)

![Marc Bteich – Threats – Requirement 1 – make clean](img/threats_clean.png)

![Marc Bteich – Threats – Requirement 1 – make build](img/threats_build.png)

![Marc Bteich – Threats – Requirement 1 – make package](img/threats_package.png)

### Vulnerabilities

Commands ran from services/vulnerabilities: make install, make clean, make build, make test, make package, make coverage and make profile. Build success means the actual pytest task and PyBuilder packaging completed with exit code 0. Generated artifacts were inspected and their archive contents and hashes recorded; configurations remain in the existing service directory.

![Marc Bteich – Vulnerabilities – Requirement 1 – make install](img/vulnerabilities_install.png)

![Marc Bteich – Vulnerabilities – Requirement 1 – make clean](img/vulnerabilities_clean.png)

![Marc Bteich – Vulnerabilities – Requirement 1 – make build](img/vulnerabilities_build.png)

![Marc Bteich – Vulnerabilities – Requirement 1 – make package](img/vulnerabilities_package.png)

![Marc Bteich – All three services – Verification – artifact inventory](img/artifact_inventory.png)

## 5. Pytest: Strategy, Test Cases and Execution

Fixtures use Elie’s make_test_app, stub_clients and token_for helpers. Each test gets a separate temporary SQLite database; actual ORM constraints and Flask routes execute, while outbound audit/notification/dependency calls are recorded or supplied explicitly. No test uses database/sidrms.db. pytest.raises checks validation, missing-record, duplicate and outage exceptions. HTTP assertions verify the shared JSON error handler and role restrictions.

### Assets

41 passed, 0 failed, 0 skipped. Representative cases: IPv4/IPv6 normalization, scoped-address rejection, positive 64-bit owner IDs, string bounds, literal wildcard search, owner absence/outage, CRUD audit events, aggregate counts, cache expiry/copies/capacity and authenticated update/delete invalidation.

![Marc Bteich – Assets – Requirement 2 – make test](img/assets_test.png)

### Threats

58 passed, 0 failed, 0 skipped. Representative cases: Domain/hash/IP normalization, hash lengths, duplicate normalized indicators, search filters, Critical notifications, dependency failure before persistence, aggregate results, feed identity/schema validation, size limits, redirects, MIME type, timeout and connection errors.

![Marc Bteich – Threats – Requirement 2 – make test](img/threats_test.png)

### Vulnerabilities

49 passed, 0 failed, 0 skipped. Representative cases: CVSS 0 and 10 boundaries, NaN/infinity/boolean rejection, CVE format, positive asset identifiers, asset absence/outage, Critical notifications, ordered transitions through Closed, resolution timestamps, search, aggregates and repeatable additive index migration.

![Marc Bteich – Vulnerabilities – Requirement 2 – make test](img/vulnerabilities_test.png)

The combined current pytest regression includes all three Marc suites and Elie’s Users, Incidents and Logs suites. It passed 286 tests with 0 failures and 0 skips. The separate Sprint I unittest regression passed 34 tests. For that legacy regression only, MFA_ENFORCE_ADMIN=0 preserves the original no-MFA test workflow; current MFA tests and normal container configuration retain enforcement. An initial legacy run failed seven schema fixtures because their positional INSERT statements assumed ten Users columns. Marc’s test file now names its columns and registers cleanup before setup can fail, supporting Elie’s new MFA columns. The failed initial log is retained.

![Marc Bteich – All three services – Requirement 2 – pytest team regression](img/pytest_team_regression.png)

![Marc Bteich – All three services – Requirement 2 – sprint1 regression](img/sprint1_regression.png)

## 6. Docker: Images, Containers, Networking and Compose

Each owned Dockerfile uses python:3.13-slim, root build context, HOST=0.0.0.0, an unprivileged UID 10001 and a health probe. Runtime secrets come from .env and are excluded from build context. The shared named volume stores SQLite under /data/sidrms.db; the network uses Compose DNS. The isolated marc-sprint2 project uses marc-sprint2_sidrms-net and marc-sprint2_sidrms-data. Users and Logs run as dependencies; the mock feed runs without application secrets or a database volume. Notifications, Reports, Incidents and Playbooks were not redeveloped or required for these low-severity demo fixtures.

![Marc Bteich – All three services – Requirement 3 – docker status](img/docker_status.png)

![Marc Bteich – All three services – Requirement 3 – docker images](img/docker_images.png)

![Marc Bteich – All three services – Requirement 3 – docker network](img/docker_network.png)

![Marc Bteich – All three services – Requirement 3 – docker volume](img/docker_volume.png)

### Assets

Compose maps host 6002 to container 5002. The image built and the container answered /health and /ready with HTTP 200. make docker-run was also executed on a distinct 6100-series host port using the isolated network/volume; only those explicitly named standalone demo containers were removed afterward.

![Marc Bteich – Assets – Requirement 3 – make docker-build](img/assets_docker_build.png)

![Marc Bteich – Assets – Requirement 3 – make docker-run](img/assets_docker_run.png)

![Marc Bteich – Assets – Requirement 3 – Port mapping](img/assets_docker_ports.png)

![Marc Bteich – Assets – Requirement 3 – Container logs](img/assets_docker_logs.png)

### Threats

Compose maps host 6004 to container 5004. The image built and the container answered /health and /ready with HTTP 200. make docker-run was also executed on a distinct 6100-series host port using the isolated network/volume; only those explicitly named standalone demo containers were removed afterward.

![Marc Bteich – Threats – Requirement 3 – make docker-build](img/threats_docker_build.png)

![Marc Bteich – Threats – Requirement 3 – make docker-run](img/threats_docker_run.png)

![Marc Bteich – Threats – Requirement 3 – Port mapping](img/threats_docker_ports.png)

![Marc Bteich – Threats – Requirement 3 – Container logs](img/threats_docker_logs.png)

### Vulnerabilities

Compose maps host 6007 to container 5007. The image built and the container answered /health and /ready with HTTP 200. make docker-run was also executed on a distinct 6100-series host port using the isolated network/volume; only those explicitly named standalone demo containers were removed afterward.

![Marc Bteich – Vulnerabilities – Requirement 3 – make docker-build](img/vulnerabilities_docker_build.png)

![Marc Bteich – Vulnerabilities – Requirement 3 – make docker-run](img/vulnerabilities_docker_run.png)

![Marc Bteich – Vulnerabilities – Requirement 3 – Port mapping](img/vulnerabilities_docker_ports.png)

![Marc Bteich – Vulnerabilities – Requirement 3 – Container logs](img/vulnerabilities_docker_logs.png)

All three owned containers were stopped, their stopped state inspected, and started again. The same asset ID and contents were read after restart from the persistent volume. docker_http.json contains the observed healthy readiness responses, container-to-container feed request and asset reads before/after restart.

![Marc Bteich – All three services – Requirement 3 – docker stop](img/docker_stop.png)

![Marc Bteich – All three services – Requirement 3 – docker stopped status](img/docker_stopped_status.png)

![Marc Bteich – All three services – Requirement 3 – docker restart](img/docker_restart.png)

![Marc Bteich – All three services – Requirement 3 – docker restarted status](img/docker_restarted_status.png)

## 7. CPU, Line, Memory and Coverage Profiling

Each workload seeds 3,000 deterministic records and sends 50 real GET /internal/stats requests through Flask routes, authentication and SQLite. The procedure warms once, records five unprofiled timing runs, then applies cProfile, line_profiler and memory_profiler separately to the same workload. Line and memory targets are the real service stats methods. The baseline ran before edits; statistics-only intermediate outputs remain as stats_only_*.txt; final outputs also include the added indexes. Thus final before/after comparisons measure the combined statistics and indexing changes, rather than attributing all benefit to one edit. The environment is Windows, Python 3.13.3, SQLite 3.49.1; process RSS peaks include Flask, ORM, imports and fixture memory. Small RSS differences are not evidence of reduced allocations.

### Assets

1. Consolidate the total, Critical and type queries into one grouped type/criticality query (implemented). 2. Use indexes for exact IP lookup and type/criticality aggregation (implemented). 3. Avoid unbounded materialization in list/search with a future versioned pagination contract (deferred to preserve Sprint I responses). The separate TTL enhancement accelerates repeated detail reads.

Final workload median: 165.4 ms before and 60.4 ms after (63.5% lower). Before range 134.7–175.1 ms; after range 59.0–70.3 ms. Peak process memory: 79.0 MiB before and 80.0 MiB after. CPU and SQL overhead dominate this small aggregate workload; line output locates the query execution, while memory output shows the small bounded aggregation. These local timings are not production throughput guarantees; host scheduling and warm filesystem caches affect them.

![Marc Bteich – Assets – Requirement 4 – Before, statistics-only, and final measurements](img/assets_profile_summary.png)

![Marc Bteich – Assets – Requirement 4 – before cprofile](img/assets_before_cprofile.png)

![Marc Bteich – Assets – Requirement 4 – before line_profile](img/assets_before_line_profile.png)

![Marc Bteich – Assets – Requirement 4 – before memory](img/assets_before_memory.png)

![Marc Bteich – Assets – Requirement 4 – after cprofile](img/assets_after_cprofile.png)

![Marc Bteich – Assets – Requirement 4 – after line_profile](img/assets_after_line_profile.png)

![Marc Bteich – Assets – Requirement 4 – after memory](img/assets_after_memory.png)

Coverage from the isolated automated suite is 94%; the terminal report names every uncovered line. Build/profiling tools and tests are excluded, while startup app code is retained. The Threats total also includes the standalone feed mock, which is exercised by the separate HTTP demonstration rather than this unit coverage process. Coverage does not establish correctness by itself.

![Marc Bteich – Assets – Requirement 4 – make coverage](img/assets_coverage.png)

![Marc Bteich – Assets – Requirement 4 – Generated coverage HTML](img/assets_coverage_html.png)

### Threats

1. Derive type/severity totals from one grouped query, retaining the recent-five query (implemented: four queries become two). 2. Index selective severity searches (implemented). 3. Index date_added/id for the recent-five ordering (implemented after line profiling attributed 64.9% of service time to that lookup). Substring value/source filters still need a different search strategy.

The intermediate indexed run regressed to 240.3 ms compared with the 223.0 ms baseline. Its line profile attributed 64.9% of service time to recently_added; the date_added/id index was then added, and the identical workload rerun. The unsuccessful intermediate measurement remains in summary.csv and pre_recent_index_*.txt.

Final workload median: 223.0 ms before and 85.6 ms after (61.6% lower). Before range 222.3–311.5 ms; after range 71.5–110.8 ms. Peak process memory: 80.1 MiB before and 79.7 MiB after. CPU and SQL overhead dominate this small aggregate workload; line output locates the query execution, while memory output shows the small bounded aggregation. These local timings are not production throughput guarantees; host scheduling and warm filesystem caches affect them.

![Marc Bteich – Threats – Requirement 4 – Before, statistics-only, and final measurements](img/threats_profile_summary.png)

![Marc Bteich – Threats – Requirement 4 – before cprofile](img/threats_before_cprofile.png)

![Marc Bteich – Threats – Requirement 4 – before line_profile](img/threats_before_line_profile.png)

![Marc Bteich – Threats – Requirement 4 – before memory](img/threats_before_memory.png)

![Marc Bteich – Threats – Requirement 4 – after cprofile](img/threats_after_cprofile.png)

![Marc Bteich – Threats – Requirement 4 – after line_profile](img/threats_after_line_profile.png)

![Marc Bteich – Threats – Requirement 4 – after memory](img/threats_after_memory.png)

Coverage from the isolated automated suite is 88%; the terminal report names every uncovered line. Build/profiling tools and tests are excluded, while startup app code is retained. The Threats total also includes the standalone feed mock, which is exercised by the separate HTTP demonstration rather than this unit coverage process. Coverage does not establish correctness by itself.

![Marc Bteich – Threats – Requirement 4 – make coverage](img/threats_coverage.png)

![Marc Bteich – Threats – Requirement 4 – Generated coverage HTML](img/threats_coverage_html.png)

### Vulnerabilities

1. Replace four aggregate queries with one severity/status grouping (implemented). 2. Index exact CVE and severity/status predicates (implemented). 3. Add pagination/projections for large finding listings in a future API version (deferred to preserve response compatibility).

Final workload median: 242.7 ms before and 152.9 ms after (37.0% lower). Before range 205.0–318.0 ms; after range 102.2–574.6 ms. Peak process memory: 80.3 MiB before and 81.6 MiB after. CPU and SQL overhead dominate this small aggregate workload; line output locates the query execution, while memory output shows the small bounded aggregation. These local timings are not production throughput guarantees; host scheduling and warm filesystem caches affect them.

![Marc Bteich – Vulnerabilities – Requirement 4 – Before, statistics-only, and final measurements](img/vulnerabilities_profile_summary.png)

![Marc Bteich – Vulnerabilities – Requirement 4 – before cprofile](img/vulnerabilities_before_cprofile.png)

![Marc Bteich – Vulnerabilities – Requirement 4 – before line_profile](img/vulnerabilities_before_line_profile.png)

![Marc Bteich – Vulnerabilities – Requirement 4 – before memory](img/vulnerabilities_before_memory.png)

![Marc Bteich – Vulnerabilities – Requirement 4 – after cprofile](img/vulnerabilities_after_cprofile.png)

![Marc Bteich – Vulnerabilities – Requirement 4 – after line_profile](img/vulnerabilities_after_line_profile.png)

![Marc Bteich – Vulnerabilities – Requirement 4 – after memory](img/vulnerabilities_after_memory.png)

Coverage from the isolated automated suite is 96%; the terminal report names every uncovered line. Build/profiling tools and tests are excluded, while startup app code is retained. The Threats total also includes the standalone feed mock, which is exercised by the separate HTTP demonstration rather than this unit coverage process. Coverage does not establish correctness by itself.

![Marc Bteich – Vulnerabilities – Requirement 4 – make coverage](img/vulnerabilities_coverage.png)

![Marc Bteich – Vulnerabilities – Requirement 4 – Generated coverage HTML](img/vulnerabilities_coverage_html.png)

## 8. HTTP Status Codes and Error Handling

postman/sprint2_marc_status_codes.postman_collection.json was run with Newman, the Postman collection runtime. The disposable harness starts actual services on ephemeral loopback ports, creates fixture users, logs in through Users and keeps tokens private. Folder A passed 18 requests/36 assertions; Folder B passed 3 requests/6 assertions after the real Users server was stopped. The healthy readiness request in each service provides a recovery baseline. The shared handler rolls back database work and returns a generic 500 body, while exception details remain in server logs. Fault injection is enabled only in the disposable demonstration, not normal deployment.

### Assets

HTTP 400: An authenticated POST with an empty object is invalid input. Correct the body.

![Marc Bteich – Assets – Requirement 5 – 400 invalid input](img/assets_http_400.png)

HTTP 401: A protected GET without a token lacks authentication. Supply valid credentials.

![Marc Bteich – Assets – Requirement 5 – 401 missing token](img/assets_http_401.png)

HTTP 403: A valid user-role token is authenticated but cannot perform an admin POST. Changing the payload does not grant permission.

![Marc Bteich – Assets – Requirement 5 – 403 forbidden role](img/assets_http_403.png)

HTTP 404: An authenticated lookup of ID 999999 finds no resource.

![Marc Bteich – Assets – Requirement 5 – 404 missing record](img/assets_http_404.png)

HTTP 500: FAULT_INJECTION=1 and X-Fault-Inject: 500 trigger a controlled unexpected exception. The response reveals no stack trace or path.

![Marc Bteich – Assets – Requirement 5 – 500 controlled unexpected error](img/assets_http_500.png)

HTTP 503: The real Users dependency was stopped. /ready reports that dependency down and the service unavailable, rather than blaming input or reporting an unexpected bug.

![Marc Bteich – Assets – Requirement 5 – 503 Users dependency stopped](img/assets_http_503.png)

### Threats

HTTP 400: An authenticated POST with an empty object is invalid input. Correct the body.

![Marc Bteich – Threats – Requirement 5 – 400 invalid input](img/threats_http_400.png)

HTTP 401: A protected GET without a token lacks authentication. Supply valid credentials.

![Marc Bteich – Threats – Requirement 5 – 401 missing token](img/threats_http_401.png)

HTTP 403: A valid user-role token is authenticated but cannot perform an admin POST. Changing the payload does not grant permission.

![Marc Bteich – Threats – Requirement 5 – 403 forbidden role](img/threats_http_403.png)

HTTP 404: An authenticated lookup of ID 999999 finds no resource.

![Marc Bteich – Threats – Requirement 5 – 404 missing record](img/threats_http_404.png)

HTTP 500: FAULT_INJECTION=1 and X-Fault-Inject: 500 trigger a controlled unexpected exception. The response reveals no stack trace or path.

![Marc Bteich – Threats – Requirement 5 – 500 controlled unexpected error](img/threats_http_500.png)

HTTP 503: The real Users dependency was stopped. /ready reports that dependency down and the service unavailable, rather than blaming input or reporting an unexpected bug.

![Marc Bteich – Threats – Requirement 5 – 503 Users dependency stopped](img/threats_http_503.png)

### Vulnerabilities

HTTP 400: An authenticated POST with an empty object is invalid input. Correct the body.

![Marc Bteich – Vulnerabilities – Requirement 5 – 400 invalid input](img/vulnerabilities_http_400.png)

HTTP 401: A protected GET without a token lacks authentication. Supply valid credentials.

![Marc Bteich – Vulnerabilities – Requirement 5 – 401 missing token](img/vulnerabilities_http_401.png)

HTTP 403: A valid user-role token is authenticated but cannot perform an admin POST. Changing the payload does not grant permission.

![Marc Bteich – Vulnerabilities – Requirement 5 – 403 forbidden role](img/vulnerabilities_http_403.png)

HTTP 404: An authenticated lookup of ID 999999 finds no resource.

![Marc Bteich – Vulnerabilities – Requirement 5 – 404 missing record](img/vulnerabilities_http_404.png)

HTTP 500: FAULT_INJECTION=1 and X-Fault-Inject: 500 trigger a controlled unexpected exception. The response reveals no stack trace or path.

![Marc Bteich – Vulnerabilities – Requirement 5 – 500 controlled unexpected error](img/vulnerabilities_http_500.png)

HTTP 503: The real Users dependency was stopped. /ready reports that dependency down and the service unavailable, rather than blaming input or reporting an unexpected bug.

![Marc Bteich – Vulnerabilities – Requirement 5 – 503 Users dependency stopped](img/vulnerabilities_http_503.png)

## 9. Professional Enhancement 1 – External Threat-Intelligence Feed (Marc Bteich)

Owner: Marc Bteich. Target: Threats. An admin or analyst can POST /threats/<id>/enrich for an existing indicator. The operator-configured feed URL is not supplied by the caller. A separate mock container serves the documented example.test fixture. The client allows no redirects, forwards no bearer/service credentials, requires JSON, caps decoded response bytes at 32 KiB and sets one-second connect/read timeouts. It accepts only the expected schema, known indicator type/severity, integer confidence 0–100, bounded plain-text attribution and an indicator that matches the stored record after normalization. The returned advisory includes source attribution and never silently overwrites the trusted local severity/source.

The real mock returned EXAMPLE.TEST. and HIGH; the service returned example.test and High with SIDRMS Mock Feed attribution. A malformed/mismatched response produced 502, a delayed response produced 503, and stopping the mock produced 503. The same successful enrichment also executed across the Compose network. This is synthetic mock intelligence, not validation of a real-world threat.

![Marc Bteich – Threats – Requirement 6 – Feed retrieval, normalization and attribution](img/enhancement_http_01.png)

![Marc Bteich – Threats – Requirement 6 – Invalid external data rejected](img/enhancement_http_02.png)

![Marc Bteich – Threats – Requirement 6 – Feed timeout handled](img/enhancement_http_03.png)

![Marc Bteich – Threats – Requirement 6 – Feed connection failure handled](img/enhancement_http_04.png)

## 10. Professional Enhancement 2 – Caching Mechanism (Marc Bteich)

Owner: Marc Bteich. Target: Assets authenticated detail reads. A per-app bounded LRU-style TTL cache stores copies of serialized snapshots, never ORM objects, tokens, exceptions or authorization results. Default TTL is two seconds and capacity is 256. A lock protects lookup/fill/invalidation; successful create/update/delete operations invalidate the local cache after commit. The admin-only /assets/cache/stats endpoint exposes hit/miss/invalidation/eviction counts. TTL 0 disables caching. Authentication and role checks run before every cached route access.

The real HTTP benchmark alternated five batches of 100 warmed requests with caching disabled/enabled. Median time per response was 3.642 ms without caching and 2.708 ms with caching (25.6% lower). Both modes use the same fixture, request path and authentication. Counters demonstrate reuse; a PUT invalidates the old name, and a DELETE is followed by 404 rather than a cached stale record. The cache is process local: direct database writes and writes from other workers are visible after TTL expiry, not immediate cross-worker invalidation. Use shared caching/invalidation for a multiworker deployment that needs immediate coherence.

![Marc Bteich – Assets – Requirement 6 – HTTP cache timing](img/cache.png)

![Marc Bteich – Assets – Requirement 6 – Cache hit and miss counters](img/enhancement_http_05.png)

![Marc Bteich – Assets – Requirement 6 – Cache invalidation on update](img/enhancement_http_06.png)

![Marc Bteich – Assets – Requirement 6 – Read fresh value after update](img/enhancement_http_07.png)

![Marc Bteich – Assets – Requirement 6 – Cache invalidation counters after update](img/enhancement_http_08.png)

![Marc Bteich – Assets – Requirement 6 – Delete invalidates cached snapshot](img/enhancement_http_09.png)

![Marc Bteich – Assets – Requirement 6 – Deleted cached asset is missing](img/enhancement_http_10.png)

## 11. Professional Enhancement 3 – Database Indexing (Marc Bteich)

Owner: Marc Bteich. Targets: Assets, Threats and Vulnerabilities. New indexes cover Assets IP and type/criticality, Threats severity/type, recent date/id ordering, and Vulnerabilities CVE and severity/status. Existing primary keys and the Threats type/value unique index are retained; no redundant claim is made for those Sprint I indexes. The ORM declarations support new databases, schema.sql matches them, and upgrade_performance_indexes in database/migrate.py uses CREATE INDEX IF NOT EXISTS in a transaction. The command requires an explicit --database-url; existing student data was not migrated automatically. The migration was run twice on an existing-schema fixture without changing rows.

The owned images include database/migrate.py. The migration also executed twice successfully against the isolated Compose volume with docker compose -p marc-sprint2 exec -T assets python -m database.migrate --database-url sqlite:////data/sidrms.db. The container fixture asset remained readable after migration and restart.

![Marc Bteich – All three services – Requirement 6 – docker index migration repeat](img/docker_index_migration_repeat.png)

### Assets

On 30,000 synthetic rows, median real service search time fell from 2.892 ms to 0.382 ms per call (five batches of 40 warmed calls). The identical query returned 1 row(s) before and after. Actual EXPLAIN QUERY PLAN output and all five samples follow.

![Marc Bteich – Assets – Requirement 6 – Query plans and timings](img/indexing_assets.png)

### Threats

On 30,000 synthetic rows, median real service search time fell from 10.839 ms to 0.691 ms per call (five batches of 40 warmed calls). The identical query returned 30 row(s) before and after. Actual EXPLAIN QUERY PLAN output and all five samples follow.

![Marc Bteich – Threats – Requirement 6 – Query plans and timings](img/indexing_threats.png)

### Vulnerabilities

On 30,000 synthetic rows, median real service search time fell from 7.313 ms to 0.451 ms per call (five batches of 40 warmed calls). The identical query returned 1 row(s) before and after. Actual EXPLAIN QUERY PLAN output and all five samples follow.

![Marc Bteich – Vulnerabilities – Requirement 6 – Query plans and timings](img/indexing_vulnerabilities.png)

All three table row counts remained 30,000. The selective Threats severity query still uses a temporary B-tree for ORDER BY id; its smaller result set nevertheless measured faster. Unselective predicates and substring searches may not benefit. Indexes add disk/write overhead; the synthetic selectivity and warmed caches limit extrapolation.

## 12. Limitations and Lessons Learned

CREATES completion could not be verified: Sprint I contains reminders, not attendance evidence. It remains an outstanding human requirement under the instructor clarification. CREATES_HANDOFF.md contains the report-review agenda, booking link from Sprint I and fields for real attendance evidence. No booking or attendance has been invented. The Sprint II PDF itself adds no CREATES procedure; the earlier brief asks for a team coaching session at least three days before the deadline. As of 3 December, that timing for a 4 December deadline cannot now be satisfied retrospectively; the student must resolve it with CREATES/course staff.

Sprint I report files and database/sidrms.db were preserved. Fresh schema.sql includes Elie’s MFA fields to align with his current model; an existing Sprint I database may still need the Users owner’s additive MFA migration before using the new Users service. Marc’s index migration intentionally does not modify those teammate-owned account fields. The full nine-service deployment and teammates’ report chapters remain team integration responsibilities. No teammate-owned service was duplicated or edited.

Measurements describe this Windows environment and synthetic fixtures, not production benchmarks. The feed uses an operator-controlled local mock and per-connect/read timeouts, not a total end-to-end deadline for an arbitrarily slow streaming public server. The cache can briefly serve stale snapshots after other-process writes. Newman evidence is labelled as such; if the instructor requires the Postman desktop interface specifically, import the provided collection and capture that interface too. Review and explain the implementation personally before a demo. Do not submit a team report containing contributor placeholders.

![Marc Bteich – All three services – Verification – preservation audit](img/preservation_audit.png)

## 13. References

Official course sources: Final_Project_2026-2027-Sprint II.pdf; SPRINT 2.txt instructor clarification; PROMPT_S2_MARC.md scope. These instruction files are excluded from Git. Team implementation sources: common/testing.py, common/profiling.py, common/health.py, common/errors.py, Elie’s Users build/Docker examples and the existing Sprint II report builder. Those shared files were reused without modification.

- PyBuilder tutorial: https://pybuilder.io/documentation/tutorial
- Pytest fixtures: https://docs.pytest.org/en/stable/how-to/fixtures.html
- Docker Compose documentation: https://docs.docker.com/compose/
- Python 3.13 cProfile: https://docs.python.org/3.13/library/profile.html
- line_profiler: https://github.com/pyutils/line_profiler
- memory_profiler: https://github.com/pythonprofilers/memory_profiler
- Coverage.py: https://coverage.readthedocs.io/
- SQLite EXPLAIN QUERY PLAN: https://www.sqlite.org/eqp.html
- Requests advanced usage: https://requests.readthedocs.io/en/latest/user/advanced/
- Postman Newman: https://learning.postman.com/docs/reference/newman-cli/command-line-integration-with-newman/

AI-use disclosure: OpenAI Codex assisted with repository inspection, implementation, test creation/execution, profiling, evidence capture and report drafting. Execution records were generated on this machine; no outputs or screenshots were fabricated. Marc Bteich must review, understand and adapt the work and is responsible for the submitted explanation. Tool versions are recorded in evidence/tool_versions.txt. Report-generation dependencies are listed separately in requirements-report.txt.
