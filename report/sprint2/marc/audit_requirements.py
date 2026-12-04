"""Check the assigned plan/PDF deliverables and embedded report evidence. Developed by: Marc Bteich."""
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET
from docx import Document
from PIL import Image

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
SERVICES=('assets','threats','vulnerabilities')


# Developed by: Marc Bteich
def main():
    required_figures={'github_sprint1_history','github_sprint2_history','git_sprint1','git_history',
                      'cache','docker_status','docker_images','docker_network','docker_volume',
                      'docker_stop','docker_stopped_status','docker_restart','docker_restarted_status',
                      'docker_index_migration_repeat'}
    result={'sources':{},'services':{},'instruction_files_tracked':False}
    for name in ('SPRINT2_PLAN.md','PROMPT_S2_MARC.md','SPRINT 2.txt','Final_Project_2026-2027-Sprint II.pdf'):
        source=ROOT.parent/name
        assert source.is_file(),name
        result['sources'][name]=hashlib.sha256(source.read_bytes()).hexdigest()
    tracked=subprocess.check_output(['git','ls-files'],cwd=ROOT,text=True).splitlines()
    assert not any('SPRINT2_PLAN' in p or 'PROMPT_' in p or p.endswith('Sprint II.pdf') or p=='SPRINT 2.txt' for p in tracked)
    ignored=subprocess.run(['git','check-ignore','--no-index','-z','--stdin'],cwd=ROOT,text=True,
                           input='SPRINT2_PLAN.md\0PROMPT_S2_MARC.md\0SPRINT 2.txt\0Final_Project_2026-2027-Sprint II.pdf\0',
                           capture_output=True,check=True).stdout.rstrip('\0').split('\0')
    assert len(ignored)==4
    for svc in SERVICES:
        folder=ROOT/'services'/svc
        files=['build.py','Makefile','Dockerfile','tests/conftest.py','profiling/workload.py','profiling/run_profiles.py']
        assert all((folder/name).is_file() for name in files)
        make=(folder/'Makefile').read_text(encoding='utf-8')
        for target in ('install','build','test','coverage','profile','docker-build','docker-run','clean','package'):
            assert re.search(r'^'+target+r':',make,re.M), (svc,target)
            log=HERE/'evidence'/f'{svc}_make_{target.replace("-","_")}.txt'
            assert 'Exit code: 0' in log.read_text(encoding='utf-8')[:1500],log
        fixtures=(folder/'tests/conftest.py').read_text(encoding='utf-8')
        assert all(name in fixtures for name in ('make_test_app','stub_clients','token_for'))
        docker=(folder/'Dockerfile').read_text(encoding='utf-8')
        assert 'FROM python:3.13-slim' in docker and 'HOST=0.0.0.0' in docker
        assert 'ENV JWT_SECRET' not in docker and 'ENV SERVICE_KEY' not in docker
        for phase in ('before','after'):
            for kind in ('cprofile','line_profile','memory'):
                assert (folder/'profiling/results'/f'{phase}_{kind}.txt').is_file()
                required_figures.add(f'{svc}_{phase}_{kind}')
        for name in ('install','clean','build','package','package_metadata','test','coverage','coverage_html',
                     'profile','profile_summary','docker_build','docker_run','docker_ports','docker_logs'):
            required_figures.add(f'{svc}_{name}')
        for status in (400,401,403,404,500,503):
            required_figures.add(f'{svc}_http_{status}')
        required_figures.add('indexing_'+svc)
        result['services'][svc]={'layout':True,'nine_make_targets_executed':True,'before_after_profiles':True}
    required_figures.update(f'enhancement_http_{n:02}' for n in range(1,11))
    sections=(HERE/'SECTIONS.md').read_text(encoding='utf-8')
    headings=re.findall(r'^## (\d+)\. (.+)$',sections,re.M)
    assert [int(n) for n,_ in headings]==list(range(3,14)),headings
    exact={3:'Sprint II Overview',4:'PyBuilder and Makefile',5:'Pytest',6:'Docker',7:'Profiling',
           8:'HTTP Status Codes and Error Handling',12:'Limitations and Lessons Learned',13:'References'}
    for number,title in headings:
        if int(number) in exact:
            assert title==exact[int(number)],(number,title)
    assert '![' not in sections
    figures=re.findall(r'^\[\[img:([^]]+)\]\]$',sections,re.M)
    assert len(figures)==len(set(figures))
    assert required_figures<=set(figures),sorted(required_figures-set(figures))
    manifest={item['name']:item for item in json.loads((HERE/'img_manifest.json').read_text(encoding='utf-8'))}
    doc=Document(HERE/'Marc_Bteich_Sprint2.docx')
    paragraphs=[p.text for p in doc.paragraphs]
    blobs={hashlib.sha256(part.blob).hexdigest() for part in doc.part.package.parts if part.content_type.startswith('image/')}
    expected_parts=0
    for name in figures:
        item=manifest[name]
        assert item['caption'].startswith('Marc Bteich – ')
        assert len(item['caption'].split(' – '))>=4
        assert item['caption'] in paragraphs, ('caption missing',name)
        image=HERE/'img'/f'{name}.png'
        digest=hashlib.sha256(image.read_bytes()).hexdigest()
        if 'sha256' in item:
            assert digest==item['sha256'],name
        with Image.open(image) as im:
            if im.height/im.width<=1.25:
                assert digest in blobs, ('figure not embedded',name)
                expected_parts+=1
            else:
                step=int(im.width*1.25)
                tops=list(range(0,im.height,step))
                assert len(tops)<=3,('team builder would truncate',name)
                for top in tops:
                    stream=io.BytesIO()
                    im.crop((0,top,im.width,min(im.height,top+step))).save(stream,format='PNG')
                    assert hashlib.sha256(stream.getvalue()).hexdigest() in blobs,('figure slice not embedded',name,top)
                expected_parts+=len(tops)
    assert len(doc.inline_shapes)==expected_parts
    assert 'TOC ' in doc._element.xml
    toc=[p for p in doc.paragraphs if p.style.name.lower().startswith('toc')]
    assert toc,'Word table of contents has not been updated'
    assert not any('[Missing image:' in p or 'to be added' in p for p in paragraphs)
    observed={svc:set() for svc in SERVICES}
    for filename in ('newman_operational.json','newman_dependency_down.json'):
        evidence=json.loads((HERE/'evidence'/filename).read_text(encoding='utf-8'))
        assert not evidence['failures']
        for record in evidence['records']:
            assert record['url'] and isinstance(record['response'],dict)
            observed[record['name'].split(':')[0]].add(record['status'])
    assert all({400,401,403,404,500,503}<=statuses for statuses in observed.values())
    suite=ET.parse(HERE/'evidence/plan_audit_pytest.xml').getroot().find('testsuite')
    assert all(int(suite.attrib[name])==0 for name in ('failures','errors','skipped'))
    result.update(figures=len(figures),embedded_image_parts=expected_parts,generated_toc_entries=len(toc),
                  required_figures_verified=len(required_figures),owned_pytest_passed=int(suite.attrib['tests']),
                  all_six_statuses_per_service=True,team_builder_image_tags=True,
                  outstanding=['CREATES attendance unverified','Elie to assemble contributor chapters and perform the single Moodle submission',
                               'Remote shared sprint2 branch does not exist; coordinate this with the team without silently publishing a shared branch'])
    (HERE/'evidence/plan_audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
