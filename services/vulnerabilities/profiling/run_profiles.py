"""Real service workload, isolated database. Developed by: Marc Bteich.

Run before modifying service.py, then run after using the identical fixture and procedure.
Defaults to after; explicit before is used only on the baseline implementation.
"""
import os
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
os.environ.setdefault('JWT_SECRET', 'profile-only-secret-not-for-production')
os.environ.setdefault('SERVICE_KEY', 'profile-only-service-key-not-for-production')
from common.profiling import run_all
SEEDED = 3000

# Developed by: Marc Bteich
def build_app(db_path):
    from common.config import Config
    from common.app_factory import create_service_app
    from services.vulnerabilities.routes import vulnerabilities_bp
    Config.DATABASE_URL = f'sqlite:///{db_path.as_posix()}'
    return create_service_app('vulnerabilities', vulnerabilities_bp)

# Developed by: Marc Bteich
def seed(app):
    from common.db import db
    from models.users import User
    from models.assets import Asset
    from models.vulnerabilities import Vulnerability
    db.session.add(User(full_name='Profile Owner', username='profile_owner', email='profile@example.test',
                        department='SOC', role='admin', account_status='Active', password_hash='not-a-login'))
    db.session.commit()
    if 'vulnerabilities' == 'vulnerabilities':
        db.session.add(Asset(asset_name='Profile node', asset_type='Server', ip_address='192.0.2.1',
                             owner_id=1, department='SOC', criticality='High', status='Active'))
        db.session.commit()
    db.session.add_all(Vulnerability(title=f'Finding {n}', description='Synthetic finding', cve_id=f'CVE-2026-{n+1000}', cvss_score=7.5, severity=('Low','High','Critical')[n%3], asset_id=1, discovery_source='Profile fixture', status=('Open','In Progress','Resolved')[n%3]) for n in range(SEEDED))
    db.session.commit()

# Developed by: Marc Bteich
def workload(client):
    from common.config import Config
    headers = {'X-Service-Key': Config.SERVICE_KEY}
    for _ in range(50):
        response = client.get('/internal/stats', headers=headers)
        assert response.status_code == 200
        assert response.json['data']['total_vulnerabilities'] == SEEDED

if __name__ == '__main__':
    from services.vulnerabilities.service import VulnerabilityService
    phase = sys.argv[1] if len(sys.argv)>1 else 'after'
    if phase not in ('before','after'):
        raise SystemExit('phase must be before or after')
    run_all(service='vulnerabilities', phase=phase, build_app=build_app, seed=seed, workload=workload,
            line_targets=[VulnerabilityService.stats], memory_target=VulnerabilityService.stats,
            results_dir=Path(__file__).parent/'results',
            description=f'{SEEDED} synthetic vulnerabilities; 50 GET /internal/stats requests; same SQLite rows and routes; five timing runs')
