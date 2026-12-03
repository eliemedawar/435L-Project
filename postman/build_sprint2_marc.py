"""Postman/Newman cases for Marc's three services. Developed by: Marc Bteich."""
import json
from pathlib import Path


# Developed by: Marc Bteich
def case(service, label, method, path, status, role='admin', body=None, extra=None):
    headers = [{'key':'Content-Type','value':'application/json'}]
    if role:
        headers.append({'key':'Authorization','value':'Bearer {{token_'+role+'}}'})
    headers.extend({'key':k,'value':v} for k,v in (extra or {}).items())
    request = dict(method=method, header=headers, url='{{'+service+'_url}}'+path,
                   description=f'Marc Bteich — {service.title()} — Requirement 5 — {label}')
    if body is not None:
        request['body'] = dict(mode='raw',raw=json.dumps(body),options={'raw':{'language':'json'}})
    return dict(name=f'{service}: {label}',request=request,event=[dict(listen='test',script=dict(type='text/javascript',exec=[
        f'pm.test("HTTP {status}", () => pm.response.to.have.status({status}));',
        'pm.test("JSON response", () => pm.expect(pm.response.json()).to.be.an("object"));']))])


# Developed by: Marc Bteich
def main():
    normal, outage = [], []
    for service in ('assets','threats','vulnerabilities'):
        normal.extend([
            case(service,'400 invalid input','POST','/'+service,400,body={}),
            case(service,'401 missing token','GET','/'+service,401,role=None),
            case(service,'403 forbidden role','POST','/'+service,403,role='user',body={}),
            case(service,'404 missing record','GET','/'+service+'/999999',404),
            case(service,'500 controlled unexpected error','GET','/'+service+'/1',500,extra={'X-Fault-Inject':'500'}),
            case(service,'200 healthy readiness','GET','/ready',200,role=None)])
        outage.append(case(service,'503 Users dependency stopped','GET','/ready',503,role=None))
    collection = dict(info={'name':'Sprint II — Marc Bteich — HTTP errors',
        'schema':'https://schema.getpostman.com/json/collection/v2.1.0/collection.json',
        'description':'Run A with FAULT_INJECTION=1 only in an isolated demonstration environment. Stop Users before B. No secrets are stored in this collection.'},
        variable=[{'key':'token_admin','value':''},{'key':'token_user','value':''}],
        item=[{'name':'A - operational services','item':normal}, {'name':'B - Users stopped','item':outage}])
    target = Path(__file__).with_name('sprint2_marc_status_codes.postman_collection.json')
    target.write_text(json.dumps(collection,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'Generated {target.name}: {len(normal)+len(outage)} requests')


if __name__ == '__main__':
    main()
