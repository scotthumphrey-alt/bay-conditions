"""Save bridge and weather-related road events from 511 SF Bay (CHP and Caltrans).
511 lists events about 30 days after they start, newest first, 1,000 at a time, 60 requests an hour.
Each run first reads the newest pages, then carries on with the first full download where the last run stopped.
Kept events go to data/traffic/YYYY-MM.json as [id, start, end, source, kinds, text, bridges]. Times are as 511 gives them: local time before index.json lastLocal, true UTC from firstUTC."""
import collections, datetime as D, glob, json, os, re, subprocess, sys, time
from zoneinfo import ZoneInfo
import requests
import traffic_days
KEY=os.environ['TOKEN_511'].strip();BASE='data/traffic';PACE=float(os.environ.get('PACE','61'));STOP=time.time()+60*float(os.environ.get('MINUTES','320'))
PT=ZoneInfo('America/Los_Angeles');UTC=D.timezone.utc
BR=[('Golden Gate Bridge',r'Golden Gate Bridge'),('Bay Bridge',r'\bBay Bridge'),('Richmond–San Rafael Bridge',r'Richmond[ -]+San Rafael Bridge'),('San Mateo Bridge',r'San Mateo Bridge|Hayward Bridge'),('Dumbarton Bridge',r'Dumbarton Bridge'),('Carquinez Bridge',r'Carquinez Bridge|Zampa'),('Benicia–Martinez Bridge',r'Benicia(?:[ -]+Martinez)? Bridge'),('Antioch Bridge',r'Antioch Bridge')]
WX=re.compile(r'wind|flood|\bfog|downed|slide|snow|\bice\b|\bicy|rain|storm|weather|tornado|visibility|dust|hydroplan|erosion|wash',re.I)
os.makedirs(BASE,exist_ok=True)
def load(p,d):
    try:
        with open(p) as f:return json.load(f)
    except FileNotFoundError:return d
state=load(f'{BASE}/state.json',{'offset':0,'done':False,'newest':'','clock':{}})
files={}
def month(m):
    if m not in files:files[m]={r[0]:r for r in load(f'{BASE}/{m}.json',[])}
    return files[m]
def fetch(off):
    for k in range(8):
        t=time.time()
        try:
            r=requests.get('https://api.511.org/traffic/events',params={'api_key':KEY,'format':'json','status':'archived','limit':1000,'offset':off},timeout=240)
            if r.status_code==200:
                r.encoding='utf-8-sig';e=json.loads(r.text).get('events')
                if e is not None:
                    time.sleep(max(0,PACE-(time.time()-t)));return e
            print('offset',off,'answer',r.status_code,flush=True)
        except (requests.RequestException,ValueError) as x:print('offset',off,type(x).__name__,flush=True)   # never print the address: it holds the key
        time.sleep(90 if k<5 else 300)
    raise SystemExit('511 did not answer')
P=lambda s:D.datetime.strptime(s[:16],'%Y-%m-%dT%H:%M')
def shift(E):
    """True when 511's times are true UTC. Older ones are local time marked as UTC; Caltrans event numbers hold the local time."""
    c=collections.Counter()
    for e in E:
        m=re.search(r'-(\d{4})-(\d\d)-(\d\d)-(\d\d)-(\d\d)-\d\d-',e.get('+source_id') or '')
        if m:
            try:h=(P(e['created'])-D.datetime(*map(int,m.groups()))).total_seconds()/3600
            except ValueError:continue
            if -0.5<h<1.5:c['local']+=1
            elif 6.5<h<9.5:c['utc']+=1
    return c
def keep(E):
    days=collections.defaultdict(list)
    for e in E:days[e['created'][:10]].append(e)
    for d,L in days.items():
        c=shift(L);o=state['clock'].setdefault(d,[0,0])
        if sum(c.values())>=sum(o):state['clock'][d]=[c['local'],c['utc']]
    n=0
    for e in E:
        h=e.get('headline') or '';k=[x for x in e.get('event_subtypes') or []];src,_,txt=h.partition(' : ')
        if not txt:src,txt='',h
        b=[a for a,r in BR if re.search(r,h)]
        wx=any(WX.search(x) for x in k);shut=src=='CHP' and re.search(r'all lanes (closed|blocked)',h,re.I)
        if not(b or wx or shut):continue
        month(e['created'][:7])[e['id']]=[e['id'],e['created'][:16],(e.get('updated') or e['created'])[:16],src,k,txt.strip(),b];n+=1
    return n
def save(msg):
    for m,r in files.items():
        with open(f'{BASE}/{m}.json','w') as f:f.write('[\n'+',\n'.join(json.dumps(x,ensure_ascii=False,separators=(',',':')) for x in sorted(r.values(),key=lambda x:(x[1],x[0])))+'\n]\n')
    with open(f'{BASE}/state.json','w') as f:json.dump(state,f,separators=(',',':'),sort_keys=True)
    have=sorted(os.path.basename(p)[:7] for p in glob.glob(f'{BASE}/20*.json'));clock(have);traffic_days.main()
    if os.environ.get('GITHUB_ACTIONS'):
        g=lambda *a:subprocess.run(['git',*a],check=True)
        g('add',BASE)
        if subprocess.run(['git','diff','--cached','--quiet']).returncode:
            g('commit','-qm',msg)
            for k in range(4):
                try:g('pull','-q','--rebase');g('push','-q');break
                except subprocess.CalledProcessError:time.sleep(15)
            else:raise SystemExit('could not push')
def clock(have):
    """The first day whose times are true UTC, for the web page"""
    # a few stray records are dated years before the archive really starts, so count from the first day with regular entries
    C=sorted(d for d in state['clock'] if d>='2022-12-31');l=[d for d in C if d<'2024-06' and state['clock'][d][0]>=state['clock'][d][1] and sum(state['clock'][d])]
    last=l[-1] if l else '';u=[d for d in C if d>last and state['clock'][d][1]]
    with open(f'{BASE}/index.json','w') as f:json.dump({'months':have,'lastLocal':last,'firstUTC':u[0] if u else '','from':C[0] if C else '','to':C[-1] if C else '','done':state['done']},f)
# 1. the newest events, back to ten days before the last run
if state['newest']:
    lim=(P(state['newest'])-D.timedelta(days=10)).strftime('%Y-%m-%dT%H:%M');off=0;top=state['newest']
    while time.time()<STOP:
        E=fetch(off);
        if not E:break
        keep(E);top=max(top,max(e['created'] for e in E));off+=1000
        if max(e['created'] for e in E)<lim:break
    state['newest']=top;save('Weekly road and bridge events')
# 2. the first full download
n=0
while not state['done'] and time.time()<STOP:
    E=fetch(state['offset'])
    if not E:
        if not fetch(state['offset']):state['done']=True
        continue
    k=keep(E);state['newest']=max(state['newest'],max(e['created'] for e in E));state['offset']+=1000;n+=1
    print(state['offset'],E[-1]['created'],'kept',k,flush=True)
    if n%30==0:save('Add road and bridge events')
save('Add road and bridge events')
if os.environ.get('GITHUB_OUTPUT'):
    with open(os.environ['GITHUB_OUTPUT'],'a') as f:f.write(f"more={'false' if state['done'] else 'true'}\n")
