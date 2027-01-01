"""Read the weekly Local Notices to Mariners (PDF text) and the daily saves, and write one line per problem for the website.
Usage: python tools/aids.py FOLDER   reads FOLDER/YYYY-WW.pdf (needs pdftotext) and rewrites data/notices/history.json
       python tools/aids.py          joins history.json with live.json and writes data/notices/aids.json
Each old table row has the aid's Light List number, its status and the week it was first listed. Those are report weeks, not the day it happened."""
import collections, datetime as D, glob, json, os, re, subprocess, sys
N='data/notices/';IN=lambda l:355<=l<=385 or 4130<=l<=8020
ST=re.compile(r'OFF ?STA|ADRIFT|MISSING|SINK|DEST|DMGD|DAMAGE|BEACH|AGROUND|CAPSIZ|LEAN|SUBMERG|DRAG',re.I)
WK=lambda s:(2000+int(s[3:]),int(s[:2]))
def wday(y,w):
    """Wednesday of that notice week"""
    try:return D.date.fromisocalendar(y,min(w,D.date(y,12,28).isocalendar()[1]),3).isoformat()
    except ValueError:return ''
OLD=re.compile(r'^\s+(\d{1,5}(?:\.\d+)?)\s{2,}(\S.*?)\s{2,}([A-Z][A-Z0-9/ .,&()-]*?)\s{2,}((?!\d\d/\d\d\s)\S+)?\s+(?:((?!\d\d/\d\d\s)\S+)\s+)?(\d\d/\d\d)(?:\s+(\d\d/\d\d))?\s*$')
NEW=re.compile(r'^\s{0,4}(\S.*?)\s{2,}(\d{1,5}(?:\.\d+)?|null)\s{2,}([A-Z][A-Za-z0-9/ .,&()-]*?)\s{2,}(FD|PA)(?:\s+(\d{4}-\d\d-\d\d))?\s*$')
HD=re.compile(r'^\s{4,}(NORTHERN CALIFORNIA|CALIFORNIA)\s*[-–]\s*(.*?)\s*$')
KEEP=re.compile(r'SUNKEN|SINKING|HAZARD TO NAV|SHOAL|DEBRIS|WRECK|(?<!LIGHT )OBSTRUCTION|CAPSIZ|AGROUND|GROUNDED|STORM|FLOOD|HIGH WATER',re.I)
OUT=re.compile(r'SANTA CRUZ|MONTEREY|HUMBOLDT|EUREKA|CRESCENT|NOYO|TAHOE|MOSS LANDING|MORRO|FORT BRAGG|TRINIDAD|SHELTER COVE|SAN SIMEON|BIG SUR|CARMEL',re.I)
def clean(t):
    t=re.sub(r'\S+@\S+','[email removed]',t);t=re.sub(r'\(?\b\d{3}\)?[-. ]\s?\d{3}[-. ]\d{4}\b','[phone removed]',t);return re.sub(r'\s+',' ',t).strip()
MO='January February March April May June July August September October November December'.split()
def issued(t,y,w):
    """The date printed on the issue; it must fall within ten days of the week in the file name"""
    g=D.date.fromisoformat(wday(y,w)) if wday(y,w) else D.date(y,12,31)
    for m in re.finditer(r'\b(\d{1,2}) (%s),? (\d{4})\b|\b(\d\d)/(\d\d)/(\d{4})\b'%'|'.join(MO),t):
        try:d=D.date(int(m[3]),MO.index(m[2])+1,int(m[1])) if m[1] else D.date(int(m[6]),int(m[4]),int(m[5]))
        except ValueError:continue
        if abs((d-g).days)<=10:return d.isoformat()
    return g.isoformat()
def read(folder):
    R={};G={};weeks={};bad=[]
    for p in sorted(glob.glob(folder+'/20??-??.pdf')):
        y,w=int(os.path.basename(p)[:4]),int(os.path.basename(p)[5:7]);t=subprocess.run(['pdftotext','-layout',p,'-'],capture_output=True).stdout.decode('utf-8','replace');L=t.replace('\f','\n\f').split('\n');n=0;sec='';pg=1;weeks[f'{y}-{w:02d}']=issued(t,y,w);last=None
        for i,l in enumerate(L):
            if l.startswith('\f'):pg+=1;l=l[1:]
            u=l.strip().upper()
            if re.match(r'DISCREPANCIES \((FEDERAL|PRIVATE) AIDS\)|(FEDERAL|PRIVATE) DISCREPANCIES|PLATFORM DISCREP|TEMPORARY CHANGES|SECTION III|ADDITIONAL MSI',u):
                sec='' if u[:4] in('PLAT','TEMP','SECT','ADDI') else ('P' if 'PRIVATE' in u else 'F')+('c' if 'CORRECTED' in u else '');last=None;continue
            if not sec:continue
            if y<2025:
                m=OLD.match(l)
                if m:
                    n+=1;ll=float(m[1]);st=m[3].strip();a=m[6]
                    if last:last=None
                    if not IN(ll):continue
                    k=(ll,*WK(a));r=R.get(k)
                    if not r:
                        if 'c' in sec:r=R[k]={'l':ll,'n':m[2],'s':'','a':WK(a),'first':(y,w),'q':sec[0],'b':m[5] or ''}
                        else:r=R[k]={'l':ll,'n':m[2],'s':st,'a':WK(a),'first':(y,w),'pg':pg,'q':sec[0],'b':m[5] or ''}
                        last=r
                    if 'c' in sec:r['z']=(y,w)
                    else:
                        r['g']=(y,w);r.setdefault('all',[])
                        if st not in [q[0] for q in r['all']]:r['all'].append([st,y,w,pg])
                elif last and re.match(r'^\s{20,}\S',l) and len(l.strip())<45 and not re.search(r'\s{3,}\S',l.strip()):last['n']+=' '+l.strip()
                elif l.strip():last=None
            else:
                m=NEW.match(l)
                if m:
                    n+=1
                    if m[2]=='null':continue
                    ll=round(float(m[2]),2)
                    if not IN(ll):continue
                    o=next((r for k,r in R.items() if k[0]==ll and k[1]>=2025 and 'z' not in r and ((y-r['g'][0])*52+w-r['g'][1])<=3),None)
                    if 'c' in sec:
                        if o:o['z']=(y,w);o['zd']=m[5] or ''
                        continue
                    if not o:o=R[(ll,y,w)]={'l':ll,'n':m[1],'s':m[3].strip(),'a':(y,w),'first':(y,w),'pg':pg,'q':sec[0],'b':'','all':[]}
                    o['g']=(y,w)
                    if m[3].strip() not in [q[0] for q in o['all']]:o['all'].append([m[3].strip(),y,w,pg])
        if n<5:bad.append((y,w,n,len(t)))
        if y<2025:
            pg=1;i=0
            while i<len(L):
                l=L[i]
                if l.startswith('\f'):pg+=1
                m=HD.match(l)
                if m and KEEP.search(m[2]) and not OUT.search(m[2]):
                    B=[];j=i+1
                    while j<len(L) and j<i+30 and not HD.match(L[j]) and 'LNM:' not in L[j]:B.append(L[j]);j+=1
                    e=re.search(r'LNM:\s*(\d\d/\d\d)',L[j]) if j<len(L) else None
                    if e:
                        x=clean(' '.join(b for b in B if not re.match(r'\s*\f?\s*(Page \d+ of|Coast Guard District)',b)));k=(m[2],e[1])
                        if k not in G:G[k]={'t':m[2].strip(' -'),'a':WK(e[1]),'first':(y,w),'pg':pg,'x':x[:400]}
                        G[k]['g']=(y,w)
                i+=1
    return R,G,weeks,bad
PL=[(r'ADRIFT','adrift'),(r'OFF ?STA','off station'),(r'SINK|SUBMERG','sinking'),(r'(?:STRUCT|DBN|BUOY)? ?DEST','destroyed'),(r'AGROUND|BEACH','aground'),(r'(?<!DAYMK )(?<!TMK )(?<!DAYMK/)MISSING','missing'),(r'DAYMK (?:MISSING|DMGD|DEST)|TMK (?:MISSING|DMGD)','sign or topmark damaged'),(r'DMGD|DAMAGE|LEAN','damaged')]
def plain(st):
    for r,w in PL:
        if re.search(r,st,re.I):return w
    return ''
def main():
    h=json.load(open(N+'history.json'));L=json.load(open(N+'live.json'));W=h['weeks'];o=[];src=lambda y,w:f'{y}-{w:02d}'
    dt=lambda a:W.get(f'{a[0]}-{a[1]:02d}') or wday(*a)
    first25=min((k for k in W if k>='2025'),default='');live={}
    for r in L['n'].values():
        if r['k'] in('aid','private aid') and r['a']!='2024-04-18' and r.get('l') and plain(r['s'] or ''):live.setdefault(round(r['l'],2),[]).append(r)
    used=set()
    for r in h['aids']:
        q=next((x for x in r.get('all',[]) if plain(x[0])),None)
        if not q:continue
        begin=r['a'] if plain(r['all'][0][0]) else q[1:3];d=dt(begin);exact=0
        if r['a'][0]>=2025:
            m=next((x for x in live.get(round(r['l'],2),[]) if 'z' not in r),None)
            if m:d=m['a'];exact=1;used.add(id(m))
            elif src(*begin)==first25:continue   # already broken when this run of issues starts, so the start is unknown
        if d<'2011-01-01':continue
        z=r.get('zd') or (dt(r['z']) if 'z' in r else '') or next((x['z'] for x in live.get(round(r['l'],2),[]) if x.get('z') and x['z']>d and r['g'][0]>=2026),'')
        o.append([d,exact,round(r['l'],2),re.sub(r'\s+',' ',r['n']).strip(),plain(q[0]),z,src(q[1],q[2]),q[3] if len(q)>3 else 1,1 if r['q']=='P' else 0])
    for l,v in live.items():
        for r in v:
            if id(r) not in used and r['a']>='2011' and not any(x[2]==l and abs((D.date.fromisoformat(x[0])-D.date.fromisoformat(r['a'])).days)<=21 for x in o):o.append([r['a'],1,l,re.sub(r'\s+',' ',r['n']).strip(),plain(r['s']),r.get('z') or '','live',0,1 if r['k'][0]=='p' else 0])
    seen=set();A=[];last={}
    for x in sorted(o,key=lambda x:(x[0],x[2])):
        k=(x[0],x[3].lower())
        if k in seen:continue
        seen.add(k);q=last.get(x[2])
        # the same problem listed again: newer lists can show one aid as fixed and broken at once, and the live feed repeats the weekly list
        if q and (x[0]>='2025' or x[1] or q[1]) and (D.date.fromisoformat(x[0])-D.date.fromisoformat(max(q[0],q[5] or q[0]))).days<=45:
            q[5]=x[5] if x[5]>x[0] or not x[5] else q[5];continue
        if x[5] and x[5]<x[0]:x[5]=''
        last[x[2]]=x;A.append(x)
    M=[[dt(r['a']),r['t'],r['x'],src(*r['first']),r['pg']] for r in h['msi'] if r['a'][0]>=2011]
    for r in L['n'].values():
        if r['k']=='hazNav':M.append([r['a'],r['n'],r['x'][:400],'live',0])
    # trends: how often each aid moved, went missing or broke, and how often a top 1% day came in the 14 days before
    R=sorted(r[0] for r in json.load(open('data/days.json'))['d'] if max([x for x in(r[1] and r[1][5],r[2] and r[2][3],r[5] and r[5][2]) if x is not None],default=0)>=99)
    def rough(d):
        a=(D.date.fromisoformat(d)-D.timedelta(14)).isoformat();return any(a<=x<=d for x in R)
    T={}
    for x in A:
        t=T.setdefault(x[2],{'n':'','c':0,'r':0,'k':collections.Counter(),'d':[]});t['n']=x[3];t['c']+=1;t['r']+=rough(x[0]);t['k'][x[4]]+=1;t['d'].append(x[0])
    top=[[l,t['n'],t['c'],t['r'],dict(t['k'].most_common()),t['d']] for l,t in sorted(T.items(),key=lambda q:(-q[1]['c'],q[0])) if t['c']>1]
    old=[v for k,v in W.items()];base=[sum(map(rough,old)),len(old)]
    moved=[x for x in A if x[4] in('adrift','off station','missing','sinking','aground') and not x[1]];brk=[x for x in A if x[4] in('destroyed','damaged') and not x[1]]
    w=sorted(W);json.dump({'top':top,'base':base,'moved':[sum(rough(x[0]) for x in moved),len(moved)],'broken':[sum(rough(x[0]) for x in brk),len(brk)],'all':len(A)},open(N+'trends.json','w'),ensure_ascii=False,separators=(',',':'))
    json.dump({'from':W[w[0]],'gap':[W[max(k for k in w if k<'2024')],W[first25]] if first25 else [],'to':L['to'],'a':A,'m':sorted(M)},open(N+'aids.json','w'),ensure_ascii=False,separators=(',',':'))
    print(len(A),'moved, missing or broken;',len(M),'other notices')
if __name__=='__main__' and len(sys.argv)>1:
    R,G,W,bad=read(sys.argv[1]);os.makedirs(N,exist_ok=True)
    json.dump({'weeks':W,'aids':sorted(R.values(),key=lambda r:(r['a'],r['l'])),'msi':sorted(G.values(),key=lambda r:(r['a'],r['t']))},open(N+'history.json','w'),ensure_ascii=False,separators=(',',':'))
    print(len(W),'issues',len(R),'aid problems',len(G),'other notices','thin issues',bad[:20])
if __name__=='__main__':main()
