## 3. Sprint II Overview

Marc Bteich owns the Sprint II engineering additions to Assets (5002), Threats (5004) and Vulnerabilities (5007). The three professional enhancements are a validated external mock threat feed, a bounded Assets TTL cache, and non-destructive database indexing across these services. This report documents execution on 3 December 2026; fixture indicators and findings are synthetic laboratory data.

The work reuses the team's shared Sprint II infrastructure (common/testing.py, common/profiling.py, common/health.py) and the agreed build, Docker and Compose conventions. Elie Medawar's common infrastructure and the teammates' service files were left unchanged; Marc's root Compose edits are confined to his three services and the added mock threat feed.

The work was developed on the branch s2/marc-engineering and merged into main through pull request #3.

The last Sprint I commit is e639228053fa6588ca9091fca1b3defeaa5c1a18. It includes Marc's merged b/integration work, is the direct parent of the first Sprint II commit f7eaf056, and is preserved by the annotated sprint1-final tag.

[[img:git_sprint1]]

[[img:git_history]]

[[img:github_sprint1_history]]

[[img:github_sprint2_history]]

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

[[img:assets_install]]

[[img:assets_clean]]

[[img:assets_build]]

[[img:assets_package]]

The following is actual generated package metadata read from the saved source archive, including its name, version, author and dependencies.

[[img:assets_package_metadata]]

### Threats

Commands ran from services/threats: make install, make clean, make build, make test, make package, make coverage and make profile. Build success means the actual pytest task and PyBuilder packaging completed with exit code 0. Generated artifacts were inspected and their archive contents and hashes recorded; configurations remain in the existing service directory.

[[img:threats_install]]

[[img:threats_clean]]

[[img:threats_build]]

[[img:threats_package]]

The following is actual generated package metadata read from the saved source archive, including its name, version, author and dependencies.

[[img:threats_package_metadata]]

### Vulnerabilities

Commands ran from services/vulnerabilities: make install, make clean, make build, make test, make package, make coverage and make profile. Build success means the actual pytest task and PyBuilder packaging completed with exit code 0. Generated artifacts were inspected and their archive contents and hashes recorded; configurations remain in the existing service directory.

[[img:vulnerabilities_install]]

[[img:vulnerabilities_clean]]

[[img:vulnerabilities_build]]

[[img:vulnerabilities_package]]

The following is actual generated package metadata read from the saved source archive, including its name, version, author and dependencies.

[[img:vulnerabilities_package_metadata]]

[[img:artifact_inventory]]

## 5. Pytest

Fixtures use Elie’s make_test_app, stub_clients and token_for helpers. Each test gets a separate temporary SQLite database; actual ORM constraints and Flask routes execute, while outbound audit/notification/dependency calls are recorded or supplied explicitly. No test uses database/sidrms.db. pytest.raises checks validation, missing-record, duplicate and outage exceptions. HTTP assertions verify the shared JSON error handler and role restrictions.

### Assets

41 passed, 0 failed, 0 skipped. Representative cases: IPv4/IPv6 normalization, scoped-address rejection, positive 64-bit owner IDs, string bounds, literal wildcard search, owner absence/outage, CRUD audit events, aggregate counts, cache expiry/copies/capacity and authenticated update/delete invalidation.

[[img:assets_test]]

### Threats

58 passed, 0 failed, 0 skipped. Representative cases: Domain/hash/IP normalization, hash lengths, duplicate normalized indicators, search filters, Critical notifications, dependency failure before persistence, aggregate results, feed identity/schema validation, size limits, redirects, MIME type, timeout and connection errors.

[[img:threats_test]]

### Vulnerabilities

49 passed, 0 failed, 0 skipped. Representative cases: CVSS 0 and 10 boundaries, NaN/infinity/boolean rejection, CVE format, positive asset identifiers, asset absence/outage, Critical notifications, ordered transitions through Closed, resolution timestamps, search, aggregates and repeatable additive index migration.

[[img:vulnerabilities_test]]

The combined current pytest regression includes all three Marc suites and Elie’s Users, Incidents and Logs suites. It passed 286 tests with 0 failures and 0 skips. The separate Sprint I unittest regression passed 34 tests. For that legacy regression only, MFA_ENFORCE_ADMIN=0 preserves the original no-MFA test workflow; current MFA tests and normal container configuration retain enforcement. An initial legacy run failed seven schema fixtures because their positional INSERT statements assumed ten Users columns. Marc’s test file now names its columns and registers cleanup before setup can fail, supporting Elie’s new MFA columns. The failed initial log is retained.

[[img:pytest_team_regression]]

[[img:sprint1_regression]]

A final regression run of the three owned suites: 148 passed, 0 failed, 0 skipped.

[[img:plan_audit_pytest]]

## 6. Docker

Each owned Dockerfile uses python:3.13-slim, root build context, HOST=0.0.0.0, an unprivileged UID 10001 and a health probe. Runtime secrets come from .env and are excluded from build context. The shared named volume stores SQLite under /data/sidrms.db; the network uses Compose DNS. The isolated marc-sprint2 project uses marc-sprint2_sidrms-net and marc-sprint2_sidrms-data. Users and Logs run as dependencies; the mock feed runs without application secrets or a database volume. Notifications, Reports, Incidents and Playbooks were not redeveloped or required for these low-severity demo fixtures.

[[img:docker_status]]

[[img:docker_images]]

[[img:docker_network]]

[[img:docker_volume]]

### Assets

Compose maps host 6002 to container 5002. The image built and the container answered /health and /ready with HTTP 200. make docker-run was also executed on a distinct 6100-series host port using the isolated network/volume; only those explicitly named standalone demo containers were removed afterward.

[[img:assets_docker_build]]

[[img:assets_docker_run]]

[[img:assets_docker_ports]]

[[img:assets_docker_logs]]

### Threats

Compose maps host 6004 to container 5004. The image built and the container answered /health and /ready with HTTP 200. make docker-run was also executed on a distinct 6100-series host port using the isolated network/volume; only those explicitly named standalone demo containers were removed afterward.

[[img:threats_docker_build]]

[[img:threats_docker_run]]

[[img:threats_docker_ports]]

[[img:threats_docker_logs]]

### Vulnerabilities

Compose maps host 6007 to container 5007. The image built and the container answered /health and /ready with HTTP 200. make docker-run was also executed on a distinct 6100-series host port using the isolated network/volume; only those explicitly named standalone demo containers were removed afterward.

[[img:vulnerabilities_docker_build]]

[[img:vulnerabilities_docker_run]]

[[img:vulnerabilities_docker_ports]]

[[img:vulnerabilities_docker_logs]]

All three owned containers were stopped, their stopped state inspected, and started again. The same asset ID and contents were read after restart from the persistent volume. docker_http.json contains the observed healthy readiness responses, container-to-container feed request and asset reads before/after restart.

[[img:docker_stop]]

[[img:docker_stopped_status]]

[[img:docker_restart]]

[[img:docker_restarted_status]]

## 7. Profiling

Each workload seeds 3,000 deterministic records and sends 50 real GET /internal/stats requests through Flask routes, authentication and SQLite. The procedure warms once, records five unprofiled timing runs, then applies cProfile, line_profiler and memory_profiler separately to the same workload. Line and memory targets are the real service stats methods. The baseline ran before edits; statistics-only intermediate outputs remain as stats_only_*.txt; final outputs also include the added indexes. Thus final before/after comparisons measure the combined statistics and indexing changes, rather than attributing all benefit to one edit. The fixture and workload functions live in each service’s profiling/workload.py, and run_profiles.py is the shared-profiler entry point. The before measurements were taken on the original code, before any edit. The environment is Windows, Python 3.13.3, SQLite 3.49.1; process RSS peaks include Flask, ORM, imports and fixture memory. Small RSS differences are not evidence of reduced allocations.

A final smoke run seeded 3,000 records per service and executed the same 50 statistics requests through each workload module; the before/after timing and memory evidence is unchanged.

[[img:plan_audit_workloads]]

### Assets

1. Consolidate the total, Critical and type queries into one grouped type/criticality query (implemented). 2. Use indexes for exact IP lookup and type/criticality aggregation (implemented). 3. Avoid unbounded materialization in list/search with a future versioned pagination contract (deferred to preserve Sprint I responses). The separate TTL enhancement accelerates repeated detail reads.

Final workload median: 165.4 ms before and 60.4 ms after (63.5% lower). Before range 134.7–175.1 ms; after range 59.0–70.3 ms. Peak process memory: 79.0 MiB before and 80.0 MiB after. CPU and SQL overhead dominate this small aggregate workload; line output locates the query execution, while memory output shows the small bounded aggregation. The final memory traces show 0.000 MiB line increments after the initial RSS reading; no within-method memory hotspot or memory reduction is established by that resolution. These local timings are not production throughput guarantees; host scheduling and warm filesystem caches affect them.

[[img:assets_profile_summary]]

The command capture shows make profile executing from the service folder and writing all three profiler reports.

[[img:assets_profile]]

Before cprofile: cProfile ranks the actual request and service call chain by cumulative CPU time; ORM query execution is included.

[[img:assets_before_cprofile]]

Before line_profile: The line-profiler table attributes elapsed time and hit counts to the real statistics method, separating database retrieval from aggregation.

[[img:assets_before_line_profile]]

Before memory: The memory-profiler table records process RSS and line increments. Its first-line increment is starting process memory, not a new per-request allocation.

[[img:assets_before_memory]]

After cprofile: cProfile ranks the actual request and service call chain by cumulative CPU time; ORM query execution is included.

[[img:assets_after_cprofile]]

After line_profile: The line-profiler table attributes elapsed time and hit counts to the real statistics method, separating database retrieval from aggregation.

[[img:assets_after_line_profile]]

After memory: The memory-profiler table records process RSS and line increments. Its first-line increment is starting process memory, not a new per-request allocation.

[[img:assets_after_memory]]

Coverage from the isolated automated suite is 94%; the terminal report names every uncovered line. Build/profiling tools and tests are excluded, while startup app code is retained. The Threats total also includes the standalone feed mock, which is exercised by the separate HTTP demonstration rather than this unit coverage process. Coverage does not establish correctness by itself.

[[img:assets_coverage]]

[[img:assets_coverage_html]]

### Threats

1. Derive type/severity totals from one grouped query, retaining the recent-five query (implemented: four queries become two). 2. Index selective severity searches (implemented). 3. Index date_added/id for the recent-five ordering (implemented after line profiling attributed 64.9% of service time to that lookup). Substring value/source filters still need a different search strategy.

The intermediate indexed run regressed to 240.3 ms compared with the 223.0 ms baseline. Its line profile attributed 64.9% of service time to recently_added; the date_added/id index was then added, and the identical workload rerun. The unsuccessful intermediate measurement remains in summary.csv and pre_recent_index_*.txt.

Final workload median: 223.0 ms before and 85.6 ms after (61.6% lower). Before range 222.3–311.5 ms; after range 71.5–110.8 ms. Peak process memory: 80.1 MiB before and 79.7 MiB after. CPU and SQL overhead dominate this small aggregate workload; line output locates the query execution, while memory output shows the small bounded aggregation. The final memory traces show 0.000 MiB line increments after the initial RSS reading; no within-method memory hotspot or memory reduction is established by that resolution. These local timings are not production throughput guarantees; host scheduling and warm filesystem caches affect them.

[[img:threats_profile_summary]]

The command capture shows make profile executing from the service folder and writing all three profiler reports.

[[img:threats_profile]]

Before cprofile: cProfile ranks the actual request and service call chain by cumulative CPU time; ORM query execution is included.

[[img:threats_before_cprofile]]

Before line_profile: The line-profiler table attributes elapsed time and hit counts to the real statistics method, separating database retrieval from aggregation.

[[img:threats_before_line_profile]]

Before memory: The memory-profiler table records process RSS and line increments. Its first-line increment is starting process memory, not a new per-request allocation.

[[img:threats_before_memory]]

After cprofile: cProfile ranks the actual request and service call chain by cumulative CPU time; ORM query execution is included.

[[img:threats_after_cprofile]]

After line_profile: The line-profiler table attributes elapsed time and hit counts to the real statistics method, separating database retrieval from aggregation.

[[img:threats_after_line_profile]]

After memory: The memory-profiler table records process RSS and line increments. Its first-line increment is starting process memory, not a new per-request allocation.

[[img:threats_after_memory]]

Coverage from the isolated automated suite is 88%; the terminal report names every uncovered line. Build/profiling tools and tests are excluded, while startup app code is retained. The Threats total also includes the standalone feed mock, which is exercised by the separate HTTP demonstration rather than this unit coverage process. Coverage does not establish correctness by itself.

[[img:threats_coverage]]

[[img:threats_coverage_html]]

### Vulnerabilities

1. Replace four aggregate queries with one severity/status grouping (implemented). 2. Index exact CVE and severity/status predicates (implemented). 3. Add pagination/projections for large finding listings in a future API version (deferred to preserve response compatibility).

Final workload median: 242.7 ms before and 152.9 ms after (37.0% lower). Before range 205.0–318.0 ms; after range 102.2–574.6 ms. Peak process memory: 80.3 MiB before and 81.6 MiB after. CPU and SQL overhead dominate this small aggregate workload; line output locates the query execution, while memory output shows the small bounded aggregation. The final memory traces show 0.000 MiB line increments after the initial RSS reading; no within-method memory hotspot or memory reduction is established by that resolution. These local timings are not production throughput guarantees; host scheduling and warm filesystem caches affect them.

[[img:vulnerabilities_profile_summary]]

The command capture shows make profile executing from the service folder and writing all three profiler reports.

[[img:vulnerabilities_profile]]

Before cprofile: cProfile ranks the actual request and service call chain by cumulative CPU time; ORM query execution is included.

[[img:vulnerabilities_before_cprofile]]

Before line_profile: The line-profiler table attributes elapsed time and hit counts to the real statistics method, separating database retrieval from aggregation.

[[img:vulnerabilities_before_line_profile]]

Before memory: The memory-profiler table records process RSS and line increments. Its first-line increment is starting process memory, not a new per-request allocation.

[[img:vulnerabilities_before_memory]]

After cprofile: cProfile ranks the actual request and service call chain by cumulative CPU time; ORM query execution is included.

[[img:vulnerabilities_after_cprofile]]

After line_profile: The line-profiler table attributes elapsed time and hit counts to the real statistics method, separating database retrieval from aggregation.

[[img:vulnerabilities_after_line_profile]]

After memory: The memory-profiler table records process RSS and line increments. Its first-line increment is starting process memory, not a new per-request allocation.

[[img:vulnerabilities_after_memory]]

Coverage from the isolated automated suite is 96%; the terminal report names every uncovered line. Build/profiling tools and tests are excluded, while startup app code is retained. The Threats total also includes the standalone feed mock, which is exercised by the separate HTTP demonstration rather than this unit coverage process. Coverage does not establish correctness by itself.

[[img:vulnerabilities_coverage]]

[[img:vulnerabilities_coverage_html]]

## 8. HTTP Status Codes and Error Handling

postman/sprint2_marc_status_codes.postman_collection.json was run with Newman, the Postman collection runtime. The disposable harness starts actual services on ephemeral loopback ports, creates fixture users, logs in through Users and keeps tokens private. Folder A passed 18 requests/36 assertions; Folder B passed 3 requests/6 assertions after the real Users server was stopped. The healthy readiness request in each service provides a recovery baseline. The shared handler rolls back database work and returns a generic 500 body, while exception details remain in server logs. Fault injection is enabled only in the disposable demonstration, not normal deployment.

### Assets

HTTP 400: An authenticated POST with an empty object is invalid input. Correct the body.

[[img:assets_http_400]]

HTTP 401: A protected GET without a token lacks authentication. Supply valid credentials.

[[img:assets_http_401]]

HTTP 403: A valid user-role token is authenticated but cannot perform an admin POST. Changing the payload does not grant permission.

[[img:assets_http_403]]

HTTP 404: An authenticated lookup of ID 999999 finds no resource.

[[img:assets_http_404]]

HTTP 500: FAULT_INJECTION=1 and X-Fault-Inject: 500 trigger a controlled unexpected exception. The response reveals no stack trace or path.

[[img:assets_http_500]]

HTTP 503: The real Users dependency was stopped. /ready reports that dependency down and the service unavailable, rather than blaming input or reporting an unexpected bug.

[[img:assets_http_503]]

### Threats

HTTP 400: An authenticated POST with an empty object is invalid input. Correct the body.

[[img:threats_http_400]]

HTTP 401: A protected GET without a token lacks authentication. Supply valid credentials.

[[img:threats_http_401]]

HTTP 403: A valid user-role token is authenticated but cannot perform an admin POST. Changing the payload does not grant permission.

[[img:threats_http_403]]

HTTP 404: An authenticated lookup of ID 999999 finds no resource.

[[img:threats_http_404]]

HTTP 500: FAULT_INJECTION=1 and X-Fault-Inject: 500 trigger a controlled unexpected exception. The response reveals no stack trace or path.

[[img:threats_http_500]]

HTTP 503: The real Users dependency was stopped. /ready reports that dependency down and the service unavailable, rather than blaming input or reporting an unexpected bug.

[[img:threats_http_503]]

### Vulnerabilities

HTTP 400: An authenticated POST with an empty object is invalid input. Correct the body.

[[img:vulnerabilities_http_400]]

HTTP 401: A protected GET without a token lacks authentication. Supply valid credentials.

[[img:vulnerabilities_http_401]]

HTTP 403: A valid user-role token is authenticated but cannot perform an admin POST. Changing the payload does not grant permission.

[[img:vulnerabilities_http_403]]

HTTP 404: An authenticated lookup of ID 999999 finds no resource.

[[img:vulnerabilities_http_404]]

HTTP 500: FAULT_INJECTION=1 and X-Fault-Inject: 500 trigger a controlled unexpected exception. The response reveals no stack trace or path.

[[img:vulnerabilities_http_500]]

HTTP 503: The real Users dependency was stopped. /ready reports that dependency down and the service unavailable, rather than blaming input or reporting an unexpected bug.

[[img:vulnerabilities_http_503]]

## 9. Professional Enhancement 1 – External Threat-Intelligence Feed (Marc Bteich)

Owner: Marc Bteich. Target: Threats. An admin or analyst can POST /threats/<id>/enrich for an existing indicator. The operator-configured feed URL is not supplied by the caller. A separate mock container serves the documented example.test fixture. The client allows no redirects, forwards no bearer/service credentials, requires JSON, caps decoded response bytes at 32 KiB and sets one-second connect/read timeouts. It accepts only the expected schema, known indicator type/severity, integer confidence 0–100, bounded plain-text attribution and an indicator that matches the stored record after normalization. The returned advisory includes source attribution and never silently overwrites the trusted local severity/source.

The real mock returned EXAMPLE.TEST. and HIGH; the service returned example.test and High with SIDRMS Mock Feed attribution. A malformed/mismatched response produced 502, a delayed response produced 503, and stopping the mock produced 503. The same successful enrichment also executed across the Compose network. This is synthetic mock intelligence, not validation of a real-world threat.

[[img:enhancement_http_01]]

[[img:enhancement_http_02]]

[[img:enhancement_http_03]]

[[img:enhancement_http_04]]

## 10. Professional Enhancement 2 – Caching Mechanism (Marc Bteich)

Owner: Marc Bteich. Target: Assets authenticated detail reads. A per-app bounded LRU-style TTL cache stores copies of serialized snapshots, never ORM objects, tokens, exceptions or authorization results. Default TTL is two seconds and capacity is 256. A lock protects lookup/fill/invalidation; successful create/update/delete operations invalidate the local cache after commit. The admin-only /assets/cache/stats endpoint exposes hit/miss/invalidation/eviction counts. TTL 0 disables caching. Authentication and role checks run before every cached route access.

The real HTTP benchmark alternated five batches of 100 warmed requests with caching disabled/enabled. Median time per response was 3.642 ms without caching and 2.708 ms with caching (25.6% lower). Both modes use the same fixture, request path and authentication. Counters demonstrate reuse; a PUT invalidates the old name, and a DELETE is followed by 404 rather than a cached stale record. The cache is process local: direct database writes and writes from other workers are visible after TTL expiry, not immediate cross-worker invalidation. Use shared caching/invalidation for a multiworker deployment that needs immediate coherence.

[[img:cache]]

[[img:enhancement_http_05]]

[[img:enhancement_http_06]]

[[img:enhancement_http_07]]

[[img:enhancement_http_08]]

[[img:enhancement_http_09]]

[[img:enhancement_http_10]]

## 11. Professional Enhancement 3 – Database Indexing (Marc Bteich)

Owner: Marc Bteich. Targets: Assets, Threats and Vulnerabilities. New indexes cover Assets IP and type/criticality, Threats severity/type, recent date/id ordering, and Vulnerabilities CVE and severity/status. Existing primary keys and the Threats type/value unique index are retained; no redundant claim is made for those Sprint I indexes. The ORM declarations support new databases, schema.sql matches them, and upgrade_performance_indexes in database/migrate.py uses CREATE INDEX IF NOT EXISTS in a transaction. The command requires an explicit --database-url; existing student data was not migrated automatically. The migration was run twice on an existing-schema fixture without changing rows.

The owned images include database/migrate.py. The migration also executed twice successfully against the isolated Compose volume with docker compose -p marc-sprint2 exec -T assets python -m database.migrate --database-url sqlite:////data/sidrms.db. The container fixture asset remained readable after migration and restart.

[[img:docker_index_migration_repeat]]

### Assets

On 30,000 synthetic rows, median real service search time fell from 2.892 ms to 0.382 ms per call (five batches of 40 warmed calls). The identical query returned 1 row(s) before and after. Actual EXPLAIN QUERY PLAN output and all five samples follow.

[[img:indexing_assets]]

### Threats

On 30,000 synthetic rows, median real service search time fell from 10.839 ms to 0.691 ms per call (five batches of 40 warmed calls). The identical query returned 30 row(s) before and after. Actual EXPLAIN QUERY PLAN output and all five samples follow.

[[img:indexing_threats]]

### Vulnerabilities

On 30,000 synthetic rows, median real service search time fell from 7.313 ms to 0.451 ms per call (five batches of 40 warmed calls). The identical query returned 1 row(s) before and after. Actual EXPLAIN QUERY PLAN output and all five samples follow.

[[img:indexing_vulnerabilities]]

All three table row counts remained 30,000. The selective Threats severity query still uses a temporary B-tree for ORDER BY id; its smaller result set nevertheless measured faster. Unselective predicates and substring searches may not benefit. Indexes add disk/write overhead; the synthetic selectivity and warmed caches limit extrapolation.

## 12. Limitations and Lessons Learned

Sprint I report files and database/sidrms.db were preserved. Fresh schema.sql includes the MFA fields of the current Users model; an existing Sprint I database receives them through the Users service’s additive migration. Marc’s index migration intentionally does not modify those teammate-owned account fields. No teammate-owned service was duplicated or edited.

Measurements describe this Windows environment and synthetic fixtures, not production benchmarks. The feed uses an operator-controlled local mock and per-connect/read timeouts, not a total end-to-end deadline for an arbitrarily slow streaming public server. The cache can briefly serve stale snapshots after other-process writes. Status-code evidence was produced with Newman, the Postman collection runtime.

[[img:preservation_audit]]

## 13. References

Course source: EECE 435L Final Project 2026-2027, Sprint II brief. Team implementation sources: common/testing.py, common/profiling.py, common/health.py, common/errors.py, Elie Medawar’s Users build/Docker examples and the Sprint II report builder; these shared files were reused without modification.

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

AI-use disclosure: OpenAI Codex assisted with repository inspection, implementation, test creation/execution, profiling, evidence capture and report drafting. Execution records were generated on this machine; no outputs or screenshots were fabricated. Tool versions are recorded in evidence/tool_versions.txt. Report-generation dependencies are listed separately in requirements-report.txt.
