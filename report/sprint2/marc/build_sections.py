"""Generate Marc's report sections from genuine evidence. Developed by: Marc Bteich."""
import csv
import importlib.util
import json
from pathlib import Path
import re
import shutil
import xml.etree.ElementTree as ET
from docx import Document
from docx.shared import Pt

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
SERVICES=('assets','threats','vulnerabilities')


# Developed by: Marc Bteich
def main():
    manifest={x['name']:x['caption'] for x in json.loads((HERE/'img_manifest.json').read_text(encoding='utf-8'))}
    lines=[]
    # Developed by: Marc Bteich
    def add(text):
        lines.extend([text.strip(),''])
    # Developed by: Marc Bteich
    def image(name):
        assert (HERE/'img'/f'{name}.png').exists(),name
        add(f'[[img:{name}]]')
    add('## 3. Sprint II Overview')
    add('Marc Bteich owns the Sprint II engineering additions to Assets (5002), Threats (5004) and Vulnerabilities (5007). '
        'The three professional enhancements are a validated external mock threat feed, a bounded Assets TTL cache, and non-destructive database indexing across these services. '
        'This report documents execution on 3 December 2026; fixture indicators and findings are synthetic laboratory data.')
    add('The official PDF and instructor clarification take priority. No duplicate Sprint II project or service copies were created. '
        'SPRINT2_PLAN.md was not noticed during implementation after the initial missing-file checks. It was read in full during the subsequent audit. '
        'The audit aligned the profiling layout, chapter headings and image tags with the plan; implementation reuses common/testing.py, common/profiling.py, service build files and Compose conventions. '
        'Elie’s common infrastructure and teammates’ service files were left unchanged. Root Compose edits are confined to Marc’s entries and the added mock feed.')
    add('Publication follows the verified PR-to-main workflow on the separate s2/marc-engineering branch; the working branch remains sprint2. '
        'The verified sprint1-final tag was published without overwriting an existing tag. The remote has s2/marc-engineering but no branch named sprint2. '
        'Neither main nor any teammate/shared branch was pushed or merged. The plan uses PRs into main; the instructor-required sprint2 branch exists locally from the preserved baseline.')
    add('Git fetch completed after allowing the slow object download to finish. The last Sprint I commit is '
        'e639228053fa6588ca9091fca1b3defeaa5c1a18: it includes Marc’s merged b/integration work and is the direct parent of the first Sprint II commit f7eaf056. '
        'The annotated sprint1-final tag preserves it. The local sprint2 branch was created at that tag and fast-forwarded to verified origin/main, preserving Elie’s existing Sprint II commits before Marc’s changes.')
    for name in ('git_sprint1','git_history','github_sprint1_history','github_sprint2_history'):
        if name in manifest:image(name)
    add('Evidence policy: the PNGs are browser screenshots of actual execution records or actual GitHub history pages. '
        'They are not pictures of source code or imitations of the Postman desktop application. Newman executed the Postman collection; every HTTP figure shows the real request, body and status. '
        'Full logs/JSON, tool outputs and provenance are retained in evidence/; long log captures explicitly identify omitted lines.')
    add('## 4. PyBuilder and Makefile')
    add('Each build.py identifies sidrms-<service> version 2.0.0, Marc Bteich as author, runtime dependencies from requirements.txt and pytest build dependencies. '
        'Custom run_tests and coverage_check tasks invoke pytest on the owned service’s tests. Source archives are generated under services/<service>/target/dist. '
        'These archives contain the service component and require the repository’s common/ and models/ packages; the Docker image is the complete runnable deployment artifact. '
        'PyBuilder uses --no-venvs inside the already isolated project .venv. Its generic warning is retained; coverage is measured by a separate pytest-cov process.')
    add('| Target | Purpose |\n|---|---|\n'
        '| install | Install the established requirements-dev.txt dependencies |\n'
        '| build | PyBuilder clean, pytest and source distribution |\n'
        '| test | Verbose isolated pytest suite |\n'
        '| coverage | Terminal missing-line report and generated HTML |\n'
        '| profile | Repeatable service workload under all three profilers |\n'
        '| docker-build | Root-context image build |\n'
        '| docker-run | Standalone container; configurable network, volume and host port |\n'
        '| clean | Remove service-local build outputs and bytecode caches |\n'
        '| package | PyBuilder source archive without rerunning tests |')
    for svc in SERVICES:
        add(f'### {svc.title()}')
        add(f'Commands ran from services/{svc}: make install, make clean, make build, make test, make package, make coverage and make profile. '
            'Build success means the actual pytest task and PyBuilder packaging completed with exit code 0. '
            'Generated artifacts were inspected and their archive contents and hashes recorded; configurations remain in the existing service directory.')
        for suffix in ('install','clean','build','package'):image(f'{svc}_{suffix}')
        add('The following is actual generated package metadata read from the saved source archive, including its name, version, author and dependencies.')
        image(f'{svc}_package_metadata')
    image('artifact_inventory')
    add('## 5. Pytest')
    add('Fixtures use Elie’s make_test_app, stub_clients and token_for helpers. Each test gets a separate temporary SQLite database; actual ORM constraints and Flask routes execute, '
        'while outbound audit/notification/dependency calls are recorded or supplied explicitly. No test uses database/sidrms.db. '
        'pytest.raises checks validation, missing-record, duplicate and outage exceptions. HTTP assertions verify the shared JSON error handler and role restrictions.')
    descriptions={
        'assets':'IPv4/IPv6 normalization, scoped-address rejection, positive 64-bit owner IDs, string bounds, literal wildcard search, owner absence/outage, CRUD audit events, aggregate counts, cache expiry/copies/capacity and authenticated update/delete invalidation.',
        'threats':'Domain/hash/IP normalization, hash lengths, duplicate normalized indicators, search filters, Critical notifications, dependency failure before persistence, aggregate results, feed identity/schema validation, size limits, redirects, MIME type, timeout and connection errors.',
        'vulnerabilities':'CVSS 0 and 10 boundaries, NaN/infinity/boolean rejection, CVE format, positive asset identifiers, asset absence/outage, Critical notifications, ordered transitions through Closed, resolution timestamps, search, aggregates and repeatable additive index migration.'}
    for svc in SERVICES:
        data=(HERE/'evidence'/f'{svc}_make_test.txt').read_text(encoding='utf-8')
        passed=int(re.findall(r'(\d+) passed',data)[-1])
        add(f'### {svc.title()}')
        add(f'{passed} passed, 0 failed, 0 skipped. Representative cases: {descriptions[svc]}')
        image(f'{svc}_test')
    team=ET.parse(HERE/'evidence/pytest_team.xml').getroot().find('testsuite')
    team_count=int(team.attrib['tests'])
    add(f'The combined current pytest regression includes all three Marc suites and Elie’s Users, Incidents and Logs suites. '
        f'It passed {team_count} tests with 0 failures and 0 skips. The separate Sprint I unittest regression passed 34 tests. '
        'For that legacy regression only, MFA_ENFORCE_ADMIN=0 preserves the original no-MFA test workflow; current MFA tests and normal container configuration retain enforcement. '
        'An initial legacy run failed seven schema fixtures because their positional INSERT statements assumed ten Users columns. '
        'Marc’s test file now names its columns and registers cleanup before setup can fail, supporting Elie’s new MFA columns. The failed initial log is retained.')
    image('pytest_team_regression')
    image('sprint1_regression')
    add('After reading SPRINT2_PLAN.md in full, the audit reran the three owned suites: 148 passed, 0 failed, 0 skipped. '
        'The report-format and workload-file corrections did not require repeating unrelated Docker demonstrations or inventing new profiling baselines.')
    image('plan_audit_pytest')
    add('## 6. Docker')
    add('Each owned Dockerfile uses python:3.13-slim, root build context, HOST=0.0.0.0, an unprivileged UID 10001 and a health probe. '
        'Runtime secrets come from .env and are excluded from build context. The shared named volume stores SQLite under /data/sidrms.db; the network uses Compose DNS. '
        'The isolated marc-sprint2 project uses marc-sprint2_sidrms-net and marc-sprint2_sidrms-data. '
        'Users and Logs run as dependencies; the mock feed runs without application secrets or a database volume. '
        'Notifications, Reports, Incidents and Playbooks were not redeveloped or required for these low-severity demo fixtures.')
    image('docker_status')
    image('docker_images')
    image('docker_network')
    image('docker_volume')
    for svc,port in zip(SERVICES,(5002,5004,5007)):
        add(f'### {svc.title()}')
        add(f'Compose maps host {port+1000} to container {port}. The image built and the container answered /health and /ready with HTTP 200. '
            'make docker-run was also executed on a distinct 6100-series host port using the isolated network/volume; only those explicitly named standalone demo containers were removed afterward.')
        for suffix in ('docker_build','docker_run','docker_ports','docker_logs'):image(f'{svc}_{suffix}')
    add('All three owned containers were stopped, their stopped state inspected, and started again. The same asset ID and contents were read after restart from the persistent volume. '
        'docker_http.json contains the observed healthy readiness responses, container-to-container feed request and asset reads before/after restart.')
    for name in ('docker_stop','docker_stopped_status','docker_restart','docker_restarted_status'):image(name)
    add('## 7. Profiling')
    add('Each workload seeds 3,000 deterministic records and sends 50 real GET /internal/stats requests through Flask routes, authentication and SQLite. '
        'The procedure warms once, records five unprofiled timing runs, then applies cProfile, line_profiler and memory_profiler separately to the same workload. '
        'Line and memory targets are the real service stats methods. The baseline ran before edits; statistics-only intermediate outputs remain as stats_only_*.txt; final outputs also include the added indexes. '
        'Thus final before/after comparisons measure the combined statistics and indexing changes, rather than attributing all benefit to one edit. '
        'The audit moved the existing fixture/workload functions unchanged into each service’s profiling/workload.py and verified AST identity and execution; run_profiles.py remains the shared-profiler entry point. '
        'Historical before/after measurements were preserved rather than replaced with new optimized runs labelled as baselines. '
        'The environment is Windows, Python 3.13.3, SQLite 3.49.1; process RSS peaks include Flask, ORM, imports and fixture memory. Small RSS differences are not evidence of reduced allocations.')
    add('The post-plan smoke run seeded 3,000 records per service and successfully executed the same 50 statistics requests through each relocated workload module. '
        'workload_relocation.json records the AST identity check; existing before/after timing and memory evidence remains unchanged.')
    image('plan_audit_workloads')
    opportunities={
        'assets':'1. Consolidate the total, Critical and type queries into one grouped type/criticality query (implemented). 2. Use indexes for exact IP lookup and type/criticality aggregation (implemented). 3. Avoid unbounded materialization in list/search with a future versioned pagination contract (deferred to preserve Sprint I responses). The separate TTL enhancement accelerates repeated detail reads.',
        'threats':'1. Derive type/severity totals from one grouped query, retaining the recent-five query (implemented: four queries become two). 2. Index selective severity searches (implemented). 3. Index date_added/id for the recent-five ordering (implemented after line profiling attributed 64.9% of service time to that lookup). Substring value/source filters still need a different search strategy.',
        'vulnerabilities':'1. Replace four aggregate queries with one severity/status grouping (implemented). 2. Index exact CVE and severity/status predicates (implemented). 3. Add pagination/projections for large finding listings in a future API version (deferred to preserve response compatibility).'}
    for svc in SERVICES:
        rows=list(csv.DictReader((ROOT/'services'/svc/'profiling/results/summary.csv').open()))
        before=next(r for r in rows if r['phase']=='before')
        after=[r for r in rows if r['phase']=='after'][-1]
        b,a=float(before['workload_median_s'])*1000,float(after['workload_median_s'])*1000
        add(f'### {svc.title()}')
        add(opportunities[svc])
        if svc == 'threats':
            add('The intermediate indexed run regressed to 240.3 ms compared with the 223.0 ms baseline. '
                'Its line profile attributed 64.9% of service time to recently_added; the date_added/id index was then added, '
                'and the identical workload rerun. The unsuccessful intermediate measurement remains in summary.csv and pre_recent_index_*.txt.')
        add(f'Final workload median: {b:.1f} ms before and {a:.1f} ms after ({(1-a/b)*100:.1f}% lower). '
            f'Before range {float(before["workload_min_s"])*1000:.1f}–{float(before["workload_max_s"])*1000:.1f} ms; '
            f'after range {float(after["workload_min_s"])*1000:.1f}–{float(after["workload_max_s"])*1000:.1f} ms. '
            f'Peak process memory: {before["peak_memory_mib"]} MiB before and {after["peak_memory_mib"]} MiB after. '
            'CPU and SQL overhead dominate this small aggregate workload; line output locates the query execution, while memory output shows the small bounded aggregation. '
            'The final memory traces show 0.000 MiB line increments after the initial RSS reading; no within-method memory hotspot or memory reduction is established by that resolution. '
            'These local timings are not production throughput guarantees; host scheduling and warm filesystem caches affect them.')
        image(f'{svc}_profile_summary')
        add('The command capture shows make profile executing from the service folder and writing all three profiler reports.')
        image(f'{svc}_profile')
        for phase in ('before','after'):
            for kind in ('cprofile','line_profile','memory'):
                explanation={'cprofile':'cProfile ranks the actual request and service call chain by cumulative CPU time; ORM query execution is included.',
                             'line_profile':'The line-profiler table attributes elapsed time and hit counts to the real statistics method, separating database retrieval from aggregation.',
                             'memory':'The memory-profiler table records process RSS and line increments. Its first-line increment is starting process memory, not a new per-request allocation.'}[kind]
                add(f'{phase.title()} {kind}: {explanation}')
                image(f'{svc}_{phase}_{kind}')
        coverage=(HERE/'evidence'/f'{svc}_make_coverage.txt').read_text()
        totals=re.findall(r'TOTAL\s+\d+\s+\d+\s+(\d+%)',coverage)
        add(f'Coverage from the isolated automated suite is {totals[-1]}; the terminal report names every uncovered line. '
            'Build/profiling tools and tests are excluded, while startup app code is retained. The Threats total also includes the standalone feed mock, '
            'which is exercised by the separate HTTP demonstration rather than this unit coverage process. Coverage does not establish correctness by itself.')
        image(f'{svc}_coverage')
        image(f'{svc}_coverage_html')
    add('## 8. HTTP Status Codes and Error Handling')
    add('postman/sprint2_marc_status_codes.postman_collection.json was run with Newman, the Postman collection runtime. '
        'The disposable harness starts actual services on ephemeral loopback ports, creates fixture users, logs in through Users and keeps tokens private. '
        'Folder A passed 18 requests/36 assertions; Folder B passed 3 requests/6 assertions after the real Users server was stopped. '
        'The healthy readiness request in each service provides a recovery baseline. The shared handler rolls back database work and returns a generic 500 body, '
        'while exception details remain in server logs. Fault injection is enabled only in the disposable demonstration, not normal deployment.')
    reasons={400:'An authenticated POST with an empty object is invalid input. Correct the body.',401:'A protected GET without a token lacks authentication. Supply valid credentials.',
        403:'A valid user-role token is authenticated but cannot perform an admin POST. Changing the payload does not grant permission.',
        404:'An authenticated lookup of ID 999999 finds no resource.',500:'FAULT_INJECTION=1 and X-Fault-Inject: 500 trigger a controlled unexpected exception. The response reveals no stack trace or path.',
        503:'The real Users dependency was stopped. /ready reports that dependency down and the service unavailable, rather than blaming input or reporting an unexpected bug.'}
    for svc in SERVICES:
        add(f'### {svc.title()}')
        for status,explanation in reasons.items():
            add(f'HTTP {status}: {explanation}')
            image(f'{svc}_http_{status}')
    add('## 9. Professional Enhancement 1 – External Threat-Intelligence Feed (Marc Bteich)')
    add('Owner: Marc Bteich. Target: Threats. An admin or analyst can POST /threats/<id>/enrich for an existing indicator. '
        'The operator-configured feed URL is not supplied by the caller. A separate mock container serves the documented example.test fixture. '
        'The client allows no redirects, forwards no bearer/service credentials, requires JSON, caps decoded response bytes at 32 KiB and sets one-second connect/read timeouts. '
        'It accepts only the expected schema, known indicator type/severity, integer confidence 0–100, bounded plain-text attribution and an indicator that matches the stored record after normalization. '
        'The returned advisory includes source attribution and never silently overwrites the trusted local severity/source.')
    add('The real mock returned EXAMPLE.TEST. and HIGH; the service returned example.test and High with SIDRMS Mock Feed attribution. '
        'A malformed/mismatched response produced 502, a delayed response produced 503, and stopping the mock produced 503. '
        'The same successful enrichment also executed across the Compose network. This is synthetic mock intelligence, not validation of a real-world threat.')
    for n in range(1,5):image(f'enhancement_http_{n:02}')
    add('## 10. Professional Enhancement 2 – Caching Mechanism (Marc Bteich)')
    cache=json.loads((HERE/'evidence/cache.json').read_text())
    add('Owner: Marc Bteich. Target: Assets authenticated detail reads. A per-app bounded LRU-style TTL cache stores copies of serialized snapshots, '
        'never ORM objects, tokens, exceptions or authorization results. Default TTL is two seconds and capacity is 256. A lock protects lookup/fill/invalidation; '
        'successful create/update/delete operations invalidate the local cache after commit. The admin-only /assets/cache/stats endpoint exposes hit/miss/invalidation/eviction counts. '
        'TTL 0 disables caching. Authentication and role checks run before every cached route access.')
    add(f'The real HTTP benchmark alternated five batches of 100 warmed requests with caching disabled/enabled. '
        f'Median time per response was {cache["median_ms"]["disabled"]:.3f} ms without caching and {cache["median_ms"]["enabled"]:.3f} ms with caching '
        f'({cache["improvement_percent"]:.1f}% lower). Both modes use the same fixture, request path and authentication. '
        'Counters demonstrate reuse; a PUT invalidates the old name, and a DELETE is followed by 404 rather than a cached stale record. '
        'The cache is process local: direct database writes and writes from other workers are visible after TTL expiry, not immediate cross-worker invalidation. '
        'Use shared caching/invalidation for a multiworker deployment that needs immediate coherence.')
    image('cache')
    for n in range(5,11):
        if f'enhancement_http_{n:02}' in manifest:image(f'enhancement_http_{n:02}')
    add('## 11. Professional Enhancement 3 – Database Indexing (Marc Bteich)')
    add('Owner: Marc Bteich. Targets: Assets, Threats and Vulnerabilities. New indexes cover Assets IP and type/criticality, Threats severity/type, '
        'recent date/id ordering, and Vulnerabilities CVE and severity/status. Existing primary keys and the Threats type/value unique index are retained; no redundant claim is made for those Sprint I indexes. '
        'The ORM declarations support new databases, schema.sql matches them, and upgrade_performance_indexes in database/migrate.py uses CREATE INDEX IF NOT EXISTS in a transaction. '
        'The command requires an explicit --database-url; existing student data was not migrated automatically. The migration was run twice on an existing-schema fixture without changing rows.')
    add('The owned images include database/migrate.py. The migration also executed twice successfully against the isolated Compose volume with '
        'docker compose -p marc-sprint2 exec -T assets python -m database.migrate --database-url sqlite:////data/sidrms.db. '
        'The container fixture asset remained readable after migration and restart.')
    image('docker_index_migration_repeat')
    indexing=json.loads((HERE/'evidence/indexing.json').read_text())
    for svc,data in indexing['cases'].items():
        add(f'### {svc.title()}')
        add(f'On 30,000 synthetic rows, median real service search time fell from {data["before"]["median_ms"]:.3f} ms to '
            f'{data["after"]["median_ms"]:.3f} ms per call (five batches of 40 warmed calls). '
            f'The identical query returned {data["after"]["returned_rows"]} row(s) before and after. Actual EXPLAIN QUERY PLAN output and all five samples follow.')
        image('indexing_'+svc)
    add('All three table row counts remained 30,000. The selective Threats severity query still uses a temporary B-tree for ORDER BY id; its smaller result set nevertheless measured faster. '
        'Unselective predicates and substring searches may not benefit. Indexes add disk/write overhead; the synthetic selectivity and warmed caches limit extrapolation.')
    add('## 12. Limitations and Lessons Learned')
    add('CREATES completion could not be verified: Sprint I contains reminders, not attendance evidence. It remains an outstanding human requirement under the instructor clarification. '
        'CREATES_HANDOFF.md contains the report-review agenda, booking link from Sprint I and fields for real attendance evidence. No booking or attendance has been invented. '
        'The Sprint II PDF itself adds no CREATES procedure; the earlier brief asks for a team coaching session at least three days before the deadline. '
        'As of 3 December, that timing for a 4 December deadline cannot now be satisfied retrospectively; the student must resolve it with CREATES/course staff.')
    add('Sprint I report files and database/sidrms.db were preserved. Fresh schema.sql includes Elie’s MFA fields to align with his current model; '
        'an existing Sprint I database may still need the Users owner’s additive MFA migration before using the new Users service. '
        'Marc’s index migration intentionally does not modify those teammate-owned account fields. '
        'The full nine-service deployment and teammates’ report chapters remain team integration responsibilities. No teammate-owned service was duplicated or edited.')
    add('Measurements describe this Windows environment and synthetic fixtures, not production benchmarks. The feed uses an operator-controlled local mock and per-connect/read timeouts, '
        'not a total end-to-end deadline for an arbitrarily slow streaming public server. The cache can briefly serve stale snapshots after other-process writes. '
        'Newman evidence is labelled as such and is accepted by the supplied team plan; optional Postman desktop captures were not produced. '
        'Review and explain the implementation personally before a demo. Do not submit a team report containing contributor placeholders.')
    image('preservation_audit')
    add('## 13. References')
    add('Official course sources: Final_Project_2026-2027-Sprint II.pdf; SPRINT 2.txt instructor clarification; PROMPT_S2_MARC.md scope; SPRINT2_PLAN.md team conventions (read in full during the follow-up audit). '
        'These instruction files are excluded from Git. Team implementation sources: common/testing.py, common/profiling.py, common/health.py, common/errors.py, '
        'Elie’s Users build/Docker examples and the existing Sprint II report builder. Those shared files were reused without modification.')
    add('- PyBuilder tutorial: https://pybuilder.io/documentation/tutorial\n'
        '- Pytest fixtures: https://docs.pytest.org/en/stable/how-to/fixtures.html\n'
        '- Docker Compose documentation: https://docs.docker.com/compose/\n'
        '- Python 3.13 cProfile: https://docs.python.org/3.13/library/profile.html\n'
        '- line_profiler: https://github.com/pyutils/line_profiler\n'
        '- memory_profiler: https://github.com/pythonprofilers/memory_profiler\n'
        '- Coverage.py: https://coverage.readthedocs.io/\n'
        '- SQLite EXPLAIN QUERY PLAN: https://www.sqlite.org/eqp.html\n'
        '- Requests advanced usage: https://requests.readthedocs.io/en/latest/user/advanced/\n'
        '- Postman Newman: https://learning.postman.com/docs/reference/newman-cli/command-line-integration-with-newman/')
    add('AI-use disclosure: OpenAI Codex assisted with repository inspection, implementation, test creation/execution, profiling, evidence capture and report drafting. '
        'Execution records were generated on this machine; no outputs or screenshots were fabricated. Marc Bteich must review, understand and adapt the work and is responsible for the submitted explanation. '
        'Tool versions are recorded in evidence/tool_versions.txt. Report-generation dependencies are listed separately in requirements-report.txt.')
    markdown='\n'.join(lines)
    (HERE/'SECTIONS.md').write_text(markdown,encoding='utf-8')
    spec=importlib.util.spec_from_file_location('sprint1_report_helpers',ROOT/'report/build_final_report.py')
    helpers=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helpers)
    document=Document()
    document.styles['Normal'].font.name='Calibri'
    document.styles['Normal'].font.size=Pt(11)
    document.add_heading('Security Incident Detection and Response Management System',0)
    document.add_paragraph('Sprint II – Marc Bteich contribution')
    document.add_paragraph('Software Tools Lab (430L), Fall 2026–2027')
    document.add_paragraph('Team: Elie Medawar, Marc Bteich, Zoulfikar Shokor')
    document.add_paragraph('3 December 2026. This document contains Marc’s sections only; merge with the team report before submission.')
    document.add_page_break()
    document.add_heading('Table of Contents',1)
    helpers.add_toc(document)
    document.add_page_break()
    # Use the plan's image tags and the existing team image conventions without modifying its builder.
    # Developed by: Marc Bteich
    def picture_handler(doc, tag):
        name=tag.removeprefix('img:')
        helpers.add_picture(doc,HERE/'img'/f'{name}.png',manifest[name],width_in=6.3,max_slices=6)
    helpers.add_markdown(document,markdown,HERE,shot_handler=picture_handler)
    document.save(HERE/'Marc_Bteich_Sprint2.docx')
    print(f'Wrote SECTIONS.md and Marc_Bteich_Sprint2.docx with {len(document.inline_shapes)} embedded images.')


if __name__=='__main__':
    main()
