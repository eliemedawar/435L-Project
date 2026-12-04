"""Run the established service workload using shared profilers. Developed by: Marc Bteich."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from services.threats.profiling.workload import SEEDED, build_app, seed, workload
from common.profiling import run_all

if __name__ == '__main__':
    from services.threats.service import ThreatService
    phase = sys.argv[1] if len(sys.argv)>1 else 'after'
    if phase not in ('before','after'):
        raise SystemExit('phase must be before or after')
    run_all(service='threats', phase=phase, build_app=build_app, seed=seed, workload=workload,
            line_targets=[ThreatService.stats], memory_target=ThreatService.stats,
            results_dir=Path(__file__).parent/'results',
            description=f'{SEEDED} synthetic threats; 50 GET /internal/stats requests; same SQLite rows and routes; five timing runs')
