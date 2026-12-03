"""Check preservation, artifact contents and evidence completeness. Developed by: Marc Bteich."""
import ast
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import subprocess
import tarfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]


# Developed by: Marc Bteich
def digest(data):
    return hashlib.sha256(data).hexdigest()


# Developed by: Marc Bteich
def main():
    # The original local file hashes were recorded before switching from b/integration.
    preserved=json.loads((ROOT/'.local/s2_preserved_hashes.json').read_text())
    for name,expected in preserved.items():
        assert digest(Path(name).read_bytes())==expected,name
        print('Original local file preserved:',str(Path(name).relative_to(ROOT)),expected)
    for name in ('report/Final_Report.docx','report/Final_Report.pdf','report/Person_B_Report.docx'):
        baseline=subprocess.check_output(['git','show','sprint1-final:'+name],cwd=ROOT)
        assert digest((ROOT/name).read_bytes())==digest(baseline),name
        print('Sprint I report unchanged:',name,digest(baseline))
    protected=['common','services/users','services/incidents','services/logs','services/notifications',
               'services/playbooks','services/reports','report/sprint2/elie']
    changes=subprocess.check_output(['git','diff','--name-only','origin/main','--',*protected],cwd=ROOT,text=True)
    assert not changes,changes
    print('Teammate-owned paths unchanged from verified origin/main.')
    tracked=subprocess.check_output(['git','ls-files'],cwd=ROOT,text=True).splitlines()
    assert not any('PROMPT_' in p or 'SPRINT2_PLAN' in p or p.endswith('Sprint II.pdf') or p=='SPRINT 2.txt' for p in tracked)
    print('Instruction files are not tracked.')
    print('sprint1-final:',subprocess.check_output(['git','rev-parse','sprint1-final^{}'],cwd=ROOT,text=True).strip())
    print('Active branch:',subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip())
    (HERE/'evidence/preservation.json').write_text(json.dumps({'original_local_hashes':preserved,'teammate_paths_unchanged':True,'instructions_untracked':True},indent=2),encoding='utf-8')


if __name__=='__main__':
    main()
