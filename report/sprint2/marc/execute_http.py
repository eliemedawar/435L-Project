"""Run genuine HTTP evidence on a disposable DB and ephemeral ports. Developed by: Marc Bteich."""
import importlib
import json
import os
from pathlib import Path
import secrets
import statistics
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
HERE = Path(__file__).resolve().parent


# Developed by: Marc Bteich
def main():
    import requests
    from werkzeug.serving import make_server, WSGIRequestHandler
    from run_command import run
    os.environ.update(JWT_SECRET=secrets.token_hex(32), SERVICE_KEY=secrets.token_hex(32), FAULT_INJECTION='1')
    from common.config import Config
    from common.app_factory import create_service_app
    from common.db import db
    from models.users import User
    from models.assets import Asset
    from models.threats import Threat
    from services.threats.feed_mock import app as feed_app
    Config.FAULT_INJECTION = True
    servers, apps, urls, records = {}, {}, {}, []
    password = secrets.token_hex(12)+'Aa!1'
    session = requests.Session()

    class QuietHandler(WSGIRequestHandler):
        # Developed by: Marc Bteich
        def log_request(self, *args, **kwargs):
            pass

    # Developed by: Marc Bteich
    def start(name, app):
        server = make_server('127.0.0.1',0,app,threaded=True,request_handler=QuietHandler)
        thread = threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        servers[name] = (server,thread)
        urls[name] = f'http://127.0.0.1:{server.server_port}'
        os.environ[name.upper()+'_URL'] = urls[name]

    # Developed by: Marc Bteich
    def stop(name):
        server,thread = servers.pop(name)
        server.shutdown()
        server.server_close()
        thread.join(5)

    with tempfile.TemporaryDirectory(prefix='marc-http-',dir=ROOT/'.local') as folder:
        Config.DATABASE_URL = 'sqlite:///'+(Path(folder)/'http.db').as_posix()
        try:
            dependencies = {'assets':('users',),'threats':('users',),'vulnerabilities':('users','assets')}
            for name in ('logs','users','assets','threats','vulnerabilities'):
                bp = getattr(importlib.import_module(f'services.{name}.routes'),name+'_bp')
                apps[name] = create_service_app(name,bp,dependencies=dependencies.get(name,()))
            with apps['users'].app_context():
                for n,role in enumerate(('admin','user'),1):
                    user = User(id=n,full_name=f'HTTP {role}',username=f'marc_{role}',email=f'{role}@marc.test',
                                department='SOC',role=role,account_status='Active')
                    user.set_password(password)
                    db.session.add(user)
                db.session.commit()
                db.session.add(Asset(id=1,asset_name='Evidence asset',asset_type='Server',ip_address='192.0.2.1',
                    owner_id=1,department='SOC',criticality='High',status='Active'))
                db.session.add(Threat(id=1,threat_type='Domain',threat_value='example.test',description='Synthetic indicator',
                                      severity='Low',source='Local fixture'))
                db.session.commit()
            for name,app in apps.items():
                start(name,app)
            start('feed',feed_app)
            os.environ['THREAT_FEED_URL'] = urls['feed']+'/indicators'
            tokens = {}
            for role in ('admin','user'):
                result = session.post(urls['users']+'/users/login',json={'username':f'marc_{role}','password':password},timeout=10)
                assert result.status_code == 200, result.text
                tokens[role] = result.json()['data']['token']
            private = dict(token_admin=tokens['admin'],token_user=tokens['user'],
                           **{name+'_url':url for name,url in urls.items()})
            env_file = Path(folder)/'private-env.json'
            env_file.write_text(json.dumps(private),encoding='utf-8')
            node = next((ROOT/'.local').glob('node-*/node.exe'))
            runner = [str(node),'postman/run_newman_folder.cjs','postman/sprint2_marc_status_codes.postman_collection.json',str(env_file)]
            run('newman_operational',runner+['A - operational services',str(HERE/'evidence/newman_operational.json')])
            headers = {'Authorization':'Bearer '+tokens['admin']}

            # Developed by: Marc Bteich
            def record(name, method, service, path, expected, body=None):
                response = session.request(method,urls[service]+path,headers=headers,json=body,timeout=6)
                assert response.status_code == expected, (name,response.status_code,response.text)
                entry = dict(operation=name,method=method,url=urls[service]+path,
                    request_headers={'Authorization':'Bearer [REDACTED]'},request=body,
                    status=response.status_code,response=response.json())
                records.append(entry)
                return response.json()

            record('Feed retrieval, normalization and attribution','POST','threats','/threats/1/enrich',200)
            os.environ['THREAT_FEED_URL'] = urls['feed']+'/invalid'
            record('Invalid external data rejected','POST','threats','/threats/1/enrich',502)
            os.environ['THREAT_FEED_URL'] = urls['feed']+'/slow'
            started=time.perf_counter()
            record('Feed timeout handled','POST','threats','/threats/1/enrich',503)
            records[-1]['elapsed_ms']=(time.perf_counter()-started)*1000
            os.environ['THREAT_FEED_URL'] = urls['feed']+'/indicators'
            stop('feed')
            record('Feed connection failure handled','POST','threats','/threats/1/enrich',503)
            # Alternating batches reduce order/drift bias. Only the TTL differs.
            from services.assets.cache import asset_cache
            timing = {'disabled':[],'enabled':[]}
            for batch in range(5):
                for mode in (('disabled','enabled') if batch%2==0 else ('enabled','disabled')):
                    with apps['assets'].app_context():
                        cache = asset_cache()
                        cache.ttl = 0 if mode=='disabled' else 2
                        cache.invalidate()
                    session.get(urls['assets']+'/assets/1',headers=headers,timeout=5).raise_for_status()
                    started=time.perf_counter()
                    for _ in range(100):
                        response=session.get(urls['assets']+'/assets/1',headers=headers,timeout=5)
                        assert response.status_code==200
                    timing[mode].append((time.perf_counter()-started)*1000/100)
            record('Cache hit and miss counters','GET','assets','/assets/cache/stats',200)
            record('Cache invalidation on update','PUT','assets','/assets/1',200,{'asset_name':'Updated evidence asset'})
            assert record('Read fresh value after update','GET','assets','/assets/1',200)['data']['asset_name']=='Updated evidence asset'
            record('Cache invalidation counters after update','GET','assets','/assets/cache/stats',200)
            record('Delete invalidates cached snapshot','DELETE','assets','/assets/1',200)
            record('Deleted cached asset is missing','GET','assets','/assets/1',404)
            medians={mode:statistics.median(values) for mode,values in timing.items()}
            cache_result=dict(workload='Real loopback HTTP: five alternating batches of 100 warmed GET /assets/1; TTL 0 vs 2s; identical authorization and fixture',
                timings_ms=timing,median_ms=medians,improvement_percent=(1-medians['enabled']/medians['disabled'])*100)
            (HERE/'evidence/cache.json').write_text(json.dumps(cache_result,indent=2),encoding='utf-8')
            print(json.dumps(cache_result,indent=2))
            (HERE/'evidence/enhancement_http.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
            stop('users')
            run('newman_dependency_down',runner+['B - Users stopped',str(HERE/'evidence/newman_dependency_down.json')])
        finally:
            session.close()
            for name in list(servers):
                stop(name)
            for app in apps.values():
                with app.app_context():
                    db.session.remove()
                    db.engine.dispose()
    print('All HTTP evidence generated from real requests; disposable database removed.')


if __name__ == '__main__':
    main()
