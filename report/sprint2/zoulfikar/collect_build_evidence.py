"""Collect Zoulfikar Shokor's evidence for requirements 1, 2 and 4 (build, tests, coverage, profiling).
Developed by: Zoulfikar Shokor.

    python report/sprint2/zoulfikar/collect_build_evidence.py [notifications,playbooks,reports]

Runs the real Makefile targets from each service folder and records their terminal output in
report/sprint2/zoulfikar/evidence/ (same format as run_evidence.py; render_evidence.py makes the images).

Profiling before/after uses the identical workload script on two versions of the code:
  before  the unchanged Sprint I code: a git worktree of `main` in .local/sprint1-baseline, with this
          service's run_profiles.py copied in (nothing else from Sprint II);
  after   the current code (make profile PHASE=after).
"""
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("run_evidence", HERE / "run_evidence.py")
run_evidence = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_evidence)
Evidence, ROOT, EVIDENCE = run_evidence.Evidence, run_evidence.ROOT, run_evidence.EVIDENCE
run_evidence.MODE = "build"            # recorded in each transcript: build tools run directly, not in Docker
BASELINE = ROOT / ".local" / "sprint1-baseline"
TITLE = {"notifications": "Notifications", "playbooks": "Playbooks", "reports": "Reports"}


# Developed by: Zoulfikar Shokor
def make(ev, service, *targets, max_lines=None):
    return ev.cmd(["make", "-C", f"services/{service}", "--no-print-directory", *targets], max_lines=max_lines)


# Developed by: Zoulfikar Shokor
def requirement_1(service):
    ev = Evidence(f"r1_{service}", TITLE[service], "Req 1 PyBuilder and Makefile")
    ev.section("make help: the Makefile targets")
    make(ev, service, "help")
    ev.section("make clean: build output and caches removed")
    make(ev, service, "clean")
    ev.cmd(f"ls services/{service}")
    ev.section("make install: runtime and development dependencies")
    make(ev, service, "install", max_lines=16)
    ev.section("make build: PyBuilder clean + run_tests + package + publish")
    code, _ = make(ev, service, "build", max_lines=46)
    ev.section("make package: source distribution without tests (PyBuilder)")
    make(ev, service, "package", max_lines=24)
    ev.section("generated files: target/dist and the packaged archive")
    ev.cmd(f"ls -R services/{service}/target/dist | head -30")
    ev.cmd(f"tar -tzf services/{service}/target/dist/sidrms-{service}-2.0.0/dist/sidrms_{service}-2.0.0.tar.gz")
    ev.cmd(f"sed -n '1,30p' services/{service}/target/dist/sidrms-{service}-2.0.0/setup.py")
    ev.save()


# Developed by: Zoulfikar Shokor
def requirement_2(service):
    ev = Evidence(f"r2_{service}", TITLE[service], "Req 2 Pytest")
    ev.section("make test: every test on a temporary database (passed / failed / skipped)")
    make(ev, service, "test")
    ev.save()


# Developed by: Zoulfikar Shokor
def baseline_worktree():
    if not BASELINE.exists():
        subprocess.run(["git", "worktree", "add", "--detach", str(BASELINE), "main"], cwd=ROOT, check=True)
    shutil.copy(ROOT / ".env", BASELINE / ".env")
    return BASELINE


# Developed by: Zoulfikar Shokor
def requirement_4(service):
    results = ROOT / "services" / service / "profiling" / "results"
    ev = Evidence(f"r4_{service}", TITLE[service], "Req 4 Profiling")
    ev.section("make coverage: pytest-cov line coverage of the service code")
    make(ev, service, "coverage")
    # before: Sprint I code in a worktree of main, same workload script
    baseline = baseline_worktree()
    target = baseline / "services" / service / "profiling"
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    shutil.copy(ROOT / "services" / service / "profiling" / "run_profiles.py", target / "run_profiles.py")
    ev.section("BEFORE: the same workload on the unchanged Sprint I code (git worktree of main)")
    ev.cmd(["git", "-C", str(baseline), "log", "--oneline", "-1"])
    ev.cmd(f"cd {baseline} && {sys.executable} services/{service}/profiling/run_profiles.py before")
    for name in ("before_cprofile.txt", "before_line_profile.txt", "before_memory.txt"):
        shutil.copy(target / "results" / name, results / name)
    before_row = (target / "results" / "summary.csv").read_text().splitlines()
    # after: current code
    (results / "summary.csv").unlink(missing_ok=True)
    ev.section("AFTER: the identical workload on the optimized code (make profile PHASE=after)")
    make(ev, service, "profile", "PHASE=after")
    after_rows = (results / "summary.csv").read_text().splitlines()
    (results / "summary.csv").write_text("\n".join([before_row[0], before_row[-1], after_rows[-1]]) + "\n")
    ev.section("before/after measurements (profiling/results/summary.csv)")
    ev.cmd(f"cat services/{service}/profiling/results/summary.csv")
    ev.cmd(f"grep -H 'function calls' services/{service}/profiling/results/before_cprofile.txt "
           f"services/{service}/profiling/results/after_cprofile.txt")
    ev.save()


# Developed by: Zoulfikar Shokor
def notification_query_plans():
    """Justification for the notification indexes: EXPLAIN QUERY PLAN on the profiling database."""
    code = r'''
import sqlite3, sys
from pathlib import Path
db = Path(".local/profiling/notifications/{phase}.db")
connection = sqlite3.connect(db)
print("indexes:", [r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='notifications'")])
for query in ("SELECT * FROM notifications WHERE user_id=5 ORDER BY created_at DESC, id DESC",
              "SELECT * FROM notifications WHERE user_id=5 AND status='Unread' ORDER BY created_at DESC, id DESC",
              "SELECT * FROM notifications WHERE severity='Critical' ORDER BY created_at DESC, id DESC"):
    print(query)
    for row in connection.execute("EXPLAIN QUERY PLAN " + query):
        print("    ", row[-1])
'''
    ev = Evidence("r4_notifications_query_plans", "Notifications", "Req 4 Profiling")
    for phase, where in (("before", BASELINE), ("after", ROOT)):
        ev.section(f"EXPLAIN QUERY PLAN on the {phase} profiling database")
        ev.write(f"$ cd {where.relative_to(ROOT) if where != ROOT else '.'} && python  # EXPLAIN QUERY PLAN ({phase})")
        _, output = ev.cmd(f"cd {where} && {sys.executable} -c \"$CODE\"",
                           env={"CODE": code.replace("{phase}", phase)}, show=False)
        ev.write(output)
    ev.save()


# Developed by: Zoulfikar Shokor
def playbooks_query_count():
    ev = Evidence("r4_playbooks_query_count", "Playbooks", "Req 4 Profiling")
    ev.section("one SQL statement to open a playbook with its actions (was two: query + lazy load)")
    ev.cmd([sys.executable, "-m", "pytest", "services/playbooks/tests/test_service.py", "-v", "-k",
            "Sprint2Optimization"])
    ev.save()


if __name__ == "__main__":
    services = sys.argv[1].split(",") if len(sys.argv) > 1 else list(TITLE)
    for service in services:
        requirement_1(service)
        requirement_2(service)
        requirement_4(service)
    if "notifications" in services:
        notification_query_plans()
    if "playbooks" in services:
        playbooks_query_count()
    print(f"evidence in {EVIDENCE.relative_to(ROOT)}")
