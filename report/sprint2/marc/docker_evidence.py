"""Operate only the isolated marc-sprint2 Compose deployment. Developed by: Marc Bteich."""
import json
from pathlib import Path
import subprocess
import sys
import time
import requests
from run_command import run, ROOT, HERE

COMPOSE = ['docker','compose','-p','marc-sprint2']


# Developed by: Marc Bteich
def main():
    run('docker_status',COMPOSE+['ps'])
    run('docker_images',['docker','image','ls','--filter','reference=sidrms-*'])
    run('docker_network',['docker','network','inspect','marc-sprint2_sidrms-net','--format','{{json .Containers}}'])
    run('docker_volume',['docker','volume','inspect','marc-sprint2_sidrms-data'])
    for service,port in [('assets',5002),('threats',5004),('vulnerabilities',5007)]:
        run(service+'_docker_ports',COMPOSE+['port',service,str(port)])
        run(service+'_docker_logs',COMPOSE+['logs','--no-color','--tail','30',service])
    # Seed only the private Compose volume. Token is captured in memory and redacted from evidence.
    seed = """
import json
from services.users.app import app
from common.db import db
from common.auth import create_token
from models.users import User
from models.assets import Asset
from models.threats import Threat
with app.app_context():
    user = User.query.filter_by(username='marc_container').first()
    if user is None:
        user = User(full_name='Marc Container Fixture',username='marc_container',email='container@marc.test',
                    department='SOC',role='admin',password_hash='not-a-login',account_status='Active')
        db.session.add(user)
        db.session.commit()
    asset = Asset.query.filter_by(asset_name='Persistent evidence asset').first()
    if asset is None:
        asset = Asset(asset_name='Persistent evidence asset',asset_type='Server',ip_address='192.0.2.50',
                      owner_id=user.id,department='SOC',criticality='High',status='Active')
        db.session.add(asset)
    threat = Threat.query.filter_by(threat_type='Domain',threat_value='example.test').first()
    if threat is None:
        threat = Threat(threat_type='Domain',threat_value='example.test',description='Synthetic container indicator',severity='Low',source='Local fixture')
        db.session.add(threat)
    db.session.commit()
    print(json.dumps(dict(token=create_token(user.id,user.username,user.role),asset_id=asset.id,threat_id=threat.id)))
"""
    result = subprocess.run(COMPOSE+['exec','-T','users','python','-'],input=seed,cwd=ROOT,text=True,capture_output=True,check=True)
    fixture = json.loads(result.stdout)
    headers = {'Authorization':'Bearer '+fixture['token']}
    records=[]
    # Developed by: Marc Bteich
    def observe(service, port, path, expected=200):
        response=requests.get(f'http://127.0.0.1:{port}{path}',headers=headers,timeout=8)
        assert response.status_code==expected, response.text
        records.append(dict(service=service,method='GET',url=response.url,status=response.status_code,response=response.json()))
        return response.json()
    for service,port in [('assets',6002),('threats',6004),('vulnerabilities',6007)]:
        observe(service,port,'/health')
        observe(service,port,'/ready')
    observe('assets',6002,f'/assets/{fixture["asset_id"]}')
    response=requests.post(f'http://127.0.0.1:6004/threats/{fixture["threat_id"]}/enrich',headers=headers,timeout=8)
    assert response.status_code==200,response.text
    records.append(dict(service='threats',method='POST',url=response.url,status=response.status_code,response=response.json()))
    run('docker_stop',COMPOSE+['stop','assets','threats','vulnerabilities'])
    run('docker_stopped_status',COMPOSE+['ps','-a'])
    run('docker_restart',COMPOSE+['start','assets','threats','vulnerabilities'])
    for _ in range(30):
        try:
            if all(requests.get(f'http://127.0.0.1:{port}/health',timeout=1).status_code==200 for port in (6002,6004,6007)):
                break
        except requests.RequestException:
            pass
        time.sleep(0.5)
    else:
        raise RuntimeError('Containers failed to restart')
    observe('assets',6002,f'/assets/{fixture["asset_id"]}')
    run('docker_restarted_status',COMPOSE+['ps'])
    path=HERE/'evidence/docker_http.json'
    path.write_text(json.dumps(records,indent=2),encoding='utf-8')
    print(json.dumps(records,indent=2))


if __name__=='__main__':
    main()
