"""Repeatable profiling runner for any service (Sprint II requirement 4). Owner: Elie Medawar.

A service's profiling/run_profiles.py describes its workload and calls run_all(). Each run:
  1. builds the service app on a private SQLite file (never database/sidrms.db) and seeds it,
  2. times the workload (median of several runs),
  3. runs it under cProfile          -> results/<phase>_cprofile.txt   (top functions by cumulative time)
  4. runs it under line_profiler     -> results/<phase>_line_profile.txt (per-line time of chosen functions)
  5. runs it under memory_profiler   -> results/<phase>_memory.txt      (peak memory + per-line increments)
  6. appends a summary row to         results/summary.csv

    python services/<svc>/profiling/run_profiles.py before    (or: after)
"""
import cProfile
import csv
import io
import pstats
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path


def run_all(*, service, phase, build_app, seed, workload, line_targets, memory_target, results_dir,
            timing_runs=5, description=""):
    """build_app(db_path) -> Flask app; seed(app); workload(client); *_targets: functions to profile by line."""
    results_dir = Path(results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)
    work_dir = Path(__file__).resolve().parents[1] / ".local" / "profiling" / service
    work_dir.mkdir(parents=True, exist_ok=True)
    db_path = work_dir / f"{phase}.db"
    db_path.unlink(missing_ok=True)

    app = build_app(db_path)
    with app.app_context():
        seed(app)
        client = app.test_client()
        workload(client)                                   # warm-up: imports, caches, connection setup

        timings = []
        for _ in range(timing_runs):
            started = time.perf_counter()
            workload(client)
            timings.append(time.perf_counter() - started)
        median = statistics.median(timings)

        profiler = cProfile.Profile()
        profiler.enable()
        workload(client)
        profiler.disable()
        buffer = io.StringIO()
        stats = pstats.Stats(profiler, stream=buffer).strip_dirs().sort_stats("cumulative")
        stats.print_stats(30)
        header = _header(service, phase, description, timings)
        (results_dir / f"{phase}_cprofile.txt").write_text(header + buffer.getvalue(), encoding="utf-8")

        from line_profiler import LineProfiler
        line_profiler = LineProfiler(*line_targets)
        line_profiler.runcall(workload, client)
        buffer = io.StringIO()
        line_profiler.print_stats(stream=buffer, output_unit=1e-3)
        (results_dir / f"{phase}_line_profile.txt").write_text(header + buffer.getvalue(), encoding="utf-8")

        from memory_profiler import LineProfiler as MemoryLineProfiler, memory_usage, show_results
        peak = max(memory_usage((workload, (client,)), interval=0.01, max_iterations=1))
        memory_lines = MemoryLineProfiler(backend="psutil")
        memory_lines.add_function(memory_target)
        memory_lines.enable()
        workload(client)
        memory_lines.disable()
        buffer = io.StringIO()
        show_results(memory_lines, stream=buffer, precision=3)
        (results_dir / f"{phase}_memory.txt").write_text(
            header + f"Peak process memory during one workload run: {peak:.1f} MiB\n\n" + buffer.getvalue(),
            encoding="utf-8")

        from common.db import db
        db.session.remove()
        db.engine.dispose()

    summary = results_dir / "summary.csv"
    new_file = not summary.exists()
    with summary.open("a", newline="") as handle:
        writer = csv.writer(handle)
        if new_file:
            writer.writerow(["timestamp", "service", "phase", "workload_median_s", "workload_min_s",
                             "workload_max_s", "peak_memory_mib", "python"])
        writer.writerow([datetime.now().isoformat(timespec="seconds"), service, phase, f"{median:.4f}",
                         f"{min(timings):.4f}", f"{max(timings):.4f}", f"{peak:.1f}", sys.version.split()[0]])
    print(f"{service} [{phase}] workload median {median * 1000:.1f} ms "
          f"(min {min(timings) * 1000:.1f}, max {max(timings) * 1000:.1f}), peak memory {peak:.1f} MiB")
    print(f"reports written to {results_dir}")
    return median, peak


def _header(service, phase, description, timings):
    return (f"Service: {service}    Phase: {phase}    Date: {datetime.now():%Y-%m-%d %H:%M}\n"
            f"Workload: {description}\n"
            f"Timing runs (s): {', '.join(f'{t:.4f}' for t in timings)}  median {statistics.median(timings):.4f}\n"
            f"Python {sys.version.split()[0]} on {sys.platform}\n" + "=" * 100 + "\n")
