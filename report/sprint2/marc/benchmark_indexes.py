"""Query-plan and real service search measurements. Developed by: Marc Bteich."""
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
os.environ.setdefault('JWT_SECRET','benchmark-only-secret')
os.environ.setdefault('SERVICE_KEY','benchmark-only-service-key')


# Developed by: Marc Bteich
def main():
    from common.config import Config
    from common.app_factory import create_service_app
    from common.db import db
    from database.migrate import upgrade_performance_indexes, PERFORMANCE_INDEXES
    from models.assets import Asset
    from models.threats import Threat
    from models.vulnerabilities import Vulnerability
    from models.users import User
    from services.assets.service import AssetService
    from services.threats.service import ThreatService
    from services.vulnerabilities.service import VulnerabilityService
    from werkzeug.datastructures import MultiDict
    from sqlalchemy import text
    count = 30000
    with tempfile.TemporaryDirectory(prefix='marc-index-', dir=ROOT/'.local') as folder:
        Config.DATABASE_URL = 'sqlite:///'+(Path(folder)/'indexes.db').as_posix()
        app = create_service_app('assets')
        with app.app_context():
            db.session.add(User(full_name='Index Owner',username='index_owner',email='index@test.invalid',
                                password_hash='not-a-login',department='SOC',role='admin'))
            db.session.commit()
            db.session.bulk_insert_mappings(Asset, [dict(id=n+1,asset_name=f'Node {n}',asset_type='Server',
                ip_address=f'10.{n//65536}.{n//256%256}.{n%256}',owner_id=1,department='SOC',
                criticality='High',status='Active') for n in range(count)])
            db.session.bulk_insert_mappings(Threat, [dict(threat_type='Domain',threat_value=f'n{n}.example.test',
                description='Index fixture',severity='High' if n%1000==0 else 'Low',source='Synthetic') for n in range(count)])
            db.session.bulk_insert_mappings(Vulnerability, [dict(title=f'Finding {n}',description='Index fixture',
                cve_id=f'CVE-2026-{1000+n}',cvss_score=7.5,severity='High',status='Open',asset_id=1,
                discovery_source='Synthetic') for n in range(count)])
            db.session.commit()
            db.session.remove()
            with db.engine.begin() as connection:
                for _,name,_ in PERFORMANCE_INDEXES:
                    connection.execute(text(f'DROP INDEX IF EXISTS {name}'))
            cases = {
                'assets': (AssetService.search, MultiDict({'ip':'10.0.117.47'}),
                           "SELECT * FROM assets WHERE ip_address='10.0.117.47' ORDER BY id"),
                'threats': (ThreatService.search, MultiDict({'severity':'High'}),
                            "SELECT * FROM threats WHERE severity='High' ORDER BY id"),
                'vulnerabilities': (VulnerabilityService.search, MultiDict({'cve':'CVE-2026-30999'}),
                            "SELECT * FROM vulnerabilities WHERE cve_id='CVE-2026-30999' ORDER BY id")}
            result = dict(rows_per_table=count,python=sys.version.split()[0],
                          sqlite=db.session.execute(text('select sqlite_version()')).scalar(),
                          workload='5 batches of 40 real search() calls per case, warmed once; median milliseconds per call',cases={})
            before_counts = {t: db.session.execute(text(f'SELECT COUNT(*) FROM {t}')).scalar() for t in cases}
            for phase in ('before','after'):
                if phase == 'after':
                    db.session.remove()
                    upgrade_performance_indexes()
                    upgrade_performance_indexes()
                for name,(search,params,sql) in cases.items():
                    plan = [list(r) for r in db.session.execute(text('EXPLAIN QUERY PLAN '+sql))]
                    expected = len(search(params))
                    assert expected > 0
                    timings = []
                    for _ in range(5):
                        started = time.perf_counter()
                        for _ in range(40):
                            assert len(search(params)) == expected
                        timings.append((time.perf_counter()-started)*1000/40)
                    result['cases'].setdefault(name,{})[phase] = dict(plan=plan,sql=sql,returned_rows=expected,
                        timings_ms=timings,median_ms=statistics.median(timings))
            assert before_counts == {t: db.session.execute(text(f'SELECT COUNT(*) FROM {t}')).scalar() for t in cases}
            result['row_counts_preserved'] = before_counts
            db.session.remove()
            db.engine.dispose()
    path = Path(__file__).parent/'evidence/indexing.json'
    path.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()
