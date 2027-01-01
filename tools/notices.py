"""Save today's Coast Guard notices for San Francisco Bay, the Delta and the nearby coast.
The Coast Guard's live feed shows current notices only, and fixed ones drop off in about two weeks, so this runs every day.
data/notices/live.json keeps every notice ever seen: k kind, n name, l Light List number, s status, a start, z corrected or ended, f first saved, g last seen."""
import datetime as D, json, os, re, sys, time
from zoneinfo import ZoneInfo
import requests
F='https://navcen.uscg.gov/sites/default/files/msi/{}_{}.geojson';P='data/notices/live.json';PT=ZoneInfo('America/Los_Angeles')
L=['discFedAid','discFedAidCor','discPriAid','discPriAidCor','hazNav','bridge','change'];NEED={'discFedAid','hazNav','bridge'}
UA={'User-Agent':'Mozilla/5.0 (compatible; bay-conditions daily save; +https://github.com/scotthumphrey-alt/bay-conditions)'}
day=lambda ms:D.datetime.fromtimestamp(ms/1000,PT).date().isoformat() if ms else ''
near=lambda y,x:y is not None and x is not None and 37.0<=y<=38.65 and -123.9<=x<=-121.2
clean=lambda t:re.sub(r'\S+@\S+','[email removed]',re.sub(r'\(?\b\d{3}\)?[-. ]\s?\d{3}[-. ]\d{4}\b(?:\s*(?:x|ext\.?)\s*\d+)?','[phone removed]',t or ''))
def layer(n):
    o=[]
    for i in range(1,40):
        for k in range(4):
            try:
                r=requests.get(F.format(n,i),headers=UA,timeout=120)
                if r.status_code in(404,403) or r.ok:break
            except requests.RequestException as x:print(n,i,type(x).__name__)
            time.sleep(20)
        else:raise SystemExit(f'{n}: no answer')
        if not r.ok:
            if i==1 and n in NEED:raise SystemExit(f'{n}: answer {r.status_code}')
            break
        try:f=r.json()['features']
        except (ValueError,KeyError):
            if i==1 and n in NEED:raise SystemExit(f'{n}: not readable')
            break
        o+=f;time.sleep(1)
        if len(f)<1000:break
    return o
def main():
    now=D.datetime.now(PT).date().isoformat();os.makedirs('data/notices',exist_ok=True)
    db=json.load(open(P)) if os.path.exists(P) else {'from':now,'n':{}};N=db['n'];c={}
    for n in L:
        fs=layer(n);c[n]=[len(fs),0]
        for f in fs:
            p=f['properties'];y,x=p.get('DECIMAL_LATITUDE'),p.get('DECIMAL_LONGITUDE')
            if not near(y,x):continue
            c[n][1]+=1;aid=n.startswith('disc');u=('a' if aid else 'm')+str(p.get('LNM_UID') or p.get('MSI_UID'));r=N.setdefault(u,{'f':now})
            if aid:
                r.update(k='aid' if 'Fed' in n else 'private aid',n=p.get('NAME'),l=round(p['LLNR'],2) if p.get('LLNR') else None,s=p.get('DISCREP_STATUS'),a=day(p.get('CREATE_DATE')),b=p.get('BNM_NUM') or '')
                if p.get('CORRECTION_DATE'):r['z']=day(p['CORRECTION_DATE'])
            else:r.update(k=n,n=p.get('AID_NAME') or (p.get('TITLE') or '').split('/')[0].strip(),s=p.get('TYPE') or p.get('SUB_CATEGORY') or '',a=day(p.get('BEGIN_DATE') or p.get('CREATE_DATE')),z=day(p.get('END_DATE')),x=clean(p.get('DESCRIPTION')))
            r.update(w=p.get('WATERWAY_NAME') or '',p=[round(y,5),round(x,5)],g=now)
    if sum(v[0] for v in c.values())<500:raise SystemExit('The feed looks too short; nothing saved')
    db['to']=now
    with open(P,'w') as f:f.write('{"from":%s,"to":%s,"n":{\n'%(json.dumps(db['from']),json.dumps(now))+',\n'.join(json.dumps(k)+':'+json.dumps(N[k],ensure_ascii=False,sort_keys=True,separators=(',',':')) for k in sorted(N))+'\n}}\n')
    print(c,len(N))
main()
