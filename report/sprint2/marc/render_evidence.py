"""Browser captures of actual execution records, never simulated terminal/Postman output.
Developed by: Marc Bteich. Raw logs/JSON remain the source of truth; captions identify their source.
"""
import csv
import hashlib
import html
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


# Developed by: Marc Bteich
def excerpt(text, limit=36):
    lines=text.splitlines()
    if len(lines)<=limit:
        return text
    return '\n'.join(lines[:8]+[f'[… {len(lines)-limit} lines omitted in this capture; full original log retained …]']+lines[-(limit-8):])


# Developed by: Marc Bteich
def main():
    images=HERE/'img'
    pages=HERE/'pages'
    images.mkdir(exist_ok=True)
    pages.mkdir(exist_ok=True)
    manifest=[]
    with sync_playwright() as browser_api:
        browser=browser_api.chromium.launch(headless=True)
        page=browser.new_page(viewport={'width':1100,'height':900},device_scale_factor=1)

        # Developed by: Marc Bteich
        def capture(name, service, requirement, operation, content, source):
            caption=f'Marc Bteich – {service} – {requirement} – {operation}'
            file=pages/(name+'.html')
            file.write_text('<!doctype html><meta charset="utf-8"><style>'
                'body{margin:0;background:#f1f5f9;color:#132237;font:16px Arial;padding:24px}'
                'h1{font-size:23px;margin:0 0 10px}p{color:#475569;margin:6px 0}'
                'pre{background:white;border:1px solid #cbd5e1;border-radius:6px;padding:18px;'
                'font:18px/1.3 Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere}'
                '</style><h1>'+html.escape(caption)+'</h1><p>Actual execution evidence viewer · browser capture · not a Postman desktop screenshot</p>'
                '<p>Source: '+html.escape(source)+'</p><pre>'+html.escape(content)+'</pre>',encoding='utf-8')
            page.set_viewport_size({'width':1100,'height':900})
            page.goto(file.as_uri())
            height=page.evaluate('document.documentElement.scrollHeight')
            page.set_viewport_size({'width':1100,'height':height})
            page.screenshot(path=str(images/(name+'.png')),full_page=False)
            manifest.append(dict(name=name,caption=caption,source=source,
                                 sha256=hashlib.sha256((images/(name+'.png')).read_bytes()).hexdigest()))

        for svc in ('assets','threats','vulnerabilities'):
            source=HERE/'evidence'/f'{svc}_package_metadata.txt'
            capture(f'{svc}_package_metadata',svc.title(),'Requirement 1','Generated package metadata',
                    source.read_text(encoding='utf-8'),str(source.relative_to(ROOT)))
            for target in ('install','build','test','package','coverage','clean','profile','docker-build','docker-run'):
                source=HERE/'evidence'/f'{svc}_make_{target.replace("-","_")}.txt'
                if source.exists():
                    capture(f'{svc}_{target.replace("-","_")}',svc.title(),
                        'Requirement 3' if target.startswith('docker') else 'Requirement 2' if target=='test' else 'Requirement 4' if target in ('coverage','profile') else 'Requirement 1',
                        f'make {target}',excerpt(source.read_text(encoding='utf-8')),str(source.relative_to(ROOT)))
            for phase in ('before','after'):
                for kind in ('cprofile','line_profile','memory'):
                    source=ROOT/'services'/svc/'profiling/results'/f'{phase}_{kind}.txt'
                    capture(f'{svc}_{phase}_{kind}',svc.title(),'Requirement 4',f'{phase} {kind}',
                            excerpt(source.read_text(encoding='utf-8')),str(source.relative_to(ROOT)))
            source=ROOT/'services'/svc/'profiling/results/summary.csv'
            capture(f'{svc}_profile_summary',svc.title(),'Requirement 4','Before, statistics-only, and final measurements',
                    source.read_text(),str(source.relative_to(ROOT)))
            coverage=ROOT/'services'/svc/'target/htmlcov/index.html'
            if coverage.exists():
                page.goto(coverage.as_uri())
                page.screenshot(path=str(images/f'{svc}_coverage_html.png'),full_page=False)
                manifest.append(dict(name=f'{svc}_coverage_html',caption=f'Marc Bteich – {svc.title()} – Requirement 4 – Generated coverage HTML',source=str(coverage.relative_to(ROOT))))
        for filename in ('newman_operational','newman_dependency_down'):
            source=HERE/'evidence'/f'{filename}.json'
            data=json.loads(source.read_text())
            assert not data['failures']
            for record in data['records']:
                svc=record['name'].split(':')[0]
                capture(f'{svc}_http_{record["status"]}',svc.title(),'Requirement 5',record['name'].split(': ',1)[1],
                    json.dumps(record,indent=2),str(source.relative_to(ROOT)))
        for source_name in ('docker_status','docker_images','docker_network','docker_volume','docker_stop',
                            'docker_stopped_status','docker_restart','docker_restarted_status','pytest_team_regression',
                            'sprint1_regression','git_history','git_sprint1','artifact_inventory','preservation_audit',
                            'docker_index_migration_repeat','plan_audit_pytest','plan_audit_workloads'):
            source=HERE/'evidence'/f'{source_name}.txt'
            if source.exists():
                capture(source_name,'All three services','Git history' if source_name.startswith('git') else 'Requirement 6' if 'migration' in source_name else 'Requirement 4' if source_name=='plan_audit_workloads' else 'Requirement 2' if 'regression' in source_name or source_name=='plan_audit_pytest' else 'Verification' if source_name in ('preservation_audit','artifact_inventory') else 'Requirement 3',
                    source_name.replace('_',' '),excerpt(source.read_text(encoding='utf-8')),str(source.relative_to(ROOT)))
        for svc in ('assets','threats','vulnerabilities'):
            source=HERE/'evidence'/f'{svc}_docker_logs.txt'
            capture(f'{svc}_docker_logs',svc.title(),'Requirement 3','Container logs',source.read_text(),str(source.relative_to(ROOT)))
            source=HERE/'evidence'/f'{svc}_docker_ports.txt'
            capture(f'{svc}_docker_ports',svc.title(),'Requirement 3','Port mapping',source.read_text(),str(source.relative_to(ROOT)))
        source=HERE/'evidence/enhancement_http.json'
        for n,record in enumerate(json.loads(source.read_text()),1):
            svc='Threats' if '/threats/' in record['url'] else 'Assets'
            capture(f'enhancement_http_{n:02}',svc,'Requirement 6',record['operation'],json.dumps(record,indent=2),str(source.relative_to(ROOT)))
        for name,title,svc in [('cache','HTTP cache timing','Assets'),('indexing','Query plans and timings','All three services')]:
            source=HERE/'evidence'/f'{name}.json'
            data=json.loads(source.read_text())
            if name=='indexing':
                for svc,case in data['cases'].items():
                    capture(f'indexing_{svc}',svc.title(),'Requirement 6',title,
                        json.dumps(dict(rows_per_table=data['rows_per_table'],workload=data['workload'],**case),indent=2),str(source.relative_to(ROOT)))
            else:
                capture(name,svc,'Requirement 6',title,json.dumps(data,indent=2),str(source.relative_to(ROOT)))
        for name in ('github_sprint1_history','github_sprint2_history'):
            if (images/(name+'.png')).exists():
                manifest.append(dict(name=name,caption=f'Marc Bteich – All three services – Git history – Actual GitHub {name.split("_")[1]} history',source='Live github.com browser page'))
        browser.close()
    (HERE/'img_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Captured {len(manifest)} genuine execution/history images; raw evidence retained.')


if __name__=='__main__':
    main()
