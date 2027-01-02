"""SF Bay Ferry: actual and scheduled times from 511 SF Bay, one file a month. Golden Gate Ferry: schedules only, because 511 has no actual times for it.
Writes data/ferries/times/YYYY-MM.json. Times are minutes after midnight, local:
  sb {date: [[route, from, to, scheduled departure, scheduled arrival, departure, arrival, 1 if the boat was tracked], ...]}   no arrival = null
  ps, ds  SF Bay Ferry schedules, and which one each date used: [[route, from, to, departure, arrival], ...]
  pg, dg  the same for Golden Gate Ferry, one line a leg
Actual times start January 2022, schedules January 2020. Key: TOKEN_511 (GitHub secret). Never print it."""
import collections, csv, datetime as D, io, json, os, subprocess, sys, time, zipfile
import requests
sys.path.insert(0,os.path.dirname(__file__))
from ferry_times_save import save
O='data/ferries/times/';K=os.environ['TOKEN_511'].strip();STOP=time.time()+60*float(os.environ.get('MINUTES','300'));os.makedirs(O,exist_ok=True)
def mins(x):
    if not x:return None
    if ':' in x:h,m,s=(int(v) for v in x.split(':'));return round(h*60+m+s/60)
    return round(int(x)/60)
def get(name,path):
    for k in range(4):
        try:
            with requests.get('https://api.511.org/transit/datafeeds',params=dict(api_key=K,operator_id='RG',historic=name),stream=True,timeout=300) as r:
                if r.status_code==404:return False
                if r.status_code!=200:print(name,'answer',r.status_code,flush=True);time.sleep(300 if r.status_code==429 else 60);continue
                with open(path,'wb') as f:
                    for b in r.iter_content(1<<20):f.write(b)
            if zipfile.is_zipfile(path):return True
        except requests.RequestException as e:print(name,type(e).__name__,flush=True)   # the message holds the key, so print only the type
        time.sleep(60)
    raise SystemExit(f'{name}: no usable file')
def month(m):
    p='/tmp/f511.zip';obs=get(m+'-so',p) if m>='2022-01' else False
    if not obs and not get(m,p):return None
    Z=zipfile.ZipFile(p);R=lambda n:csv.DictReader(io.TextIOWrapper(Z.open(n),'utf-8-sig',newline=''))
    ferry={r['route_id'] for r in R('routes.txt') if r['route_type'] in('4','1000')};S={s['stop_id']:s['stop_name'] for s in R('stops.txt')}
    tr={t['trip_id']:t for t in R('trips.txt') if t['route_id'] in ferry and t['route_id'][:3] in('SB:','GF:')}
    st=collections.defaultdict(list)
    def lines(n):
        T=io.TextIOWrapper(Z.open(n),'utf-8-sig',newline='');h=next(csv.reader([next(T)]));i=h.index('trip_id')
        for l in T:
            if 'SB:' in l or 'GF:' in l:
                v=next(csv.reader([l]))
                if v[i] in tr:yield dict(zip(h,v))
    for x in lines('stop_times.txt'):st[x['trip_id']].append((int(x['stop_sequence']),S.get(x['stop_id'],x['stop_id']),mins(x['arrival_time']),mins(x['departure_time'])))
    for v in st.values():v.sort()
    on=collections.defaultdict(set);sv={t['service_id'] for t in tr.values()}
    if 'calendar.txt' in Z.namelist():
        for c in R('calendar.txt'):
            if c['service_id'] in sv:
                a,b=(D.datetime.strptime(c[k],'%Y%m%d').date() for k in('start_date','end_date'));d=max(a,D.date.fromisoformat(m+'-01'))
                while d<=b and d.isoformat()[:7]==m:
                    if c[d.strftime('%A').lower()]=='1':on[d.isoformat()].add(c['service_id'])
                    d+=D.timedelta(1)
    for c in R('calendar_dates.txt'):
        if c['service_id'] in sv:
            d=f"{c['date'][:4]}-{c['date'][4:6]}-{c['date'][6:]}"
            if d[:7]==m:(on[d].add if c['exception_type']=='1' else on[d].discard)(c['service_id'])
    out=dict(sb=collections.defaultdict(list),ps=[],ds={},pg=[],dg={})
    for d,s in sorted(on.items()):
        a,b=set(),set()
        for t,x in tr.items():
            if x['service_id'] not in s or len(st[t])<2:continue
            r=x['route_id'][3:];v=st[t]
            if x['route_id'][:2]=='SB':a.add((r,v[0][1],v[-1][1],v[0][3],v[-1][2]))
            else:
                for p0,p1 in zip(v,v[1:]):b.add((r,p0[1],p1[1],p0[3],p1[2]))
        for q,ps,ds in((a,'ps','ds'),(b,'pg','dg')):
            if q:
                q=sorted(map(list,q),key=lambda z:(z[3],z))
                if q not in out[ps]:out[ps].append(q)
                out[ds][d]=out[ps].index(q)
    if obs:
        T=collections.defaultdict(list)
        for x in lines('stop_observations.txt'):T[x['trip_id'],x['service_date']].append(x)
        for (t,d),v in sorted(T.items()):
            s=st.get(t)
            if not s or tr[t]['route_id'][:2]!='SB':continue
            g={int(x['stop_sequence']):x for x in v};a,b=g.get(s[0][0]),g.get(s[-1][0]);
            out['sb'][f'{d[:4]}-{d[4:6]}-{d[6:]}'].append([tr[t]['route_id'][3:],s[0][1],s[-1][1],s[0][3],s[-1][2],a and mins(a['observed_departure_time']),b and mins(b['observed_arrival_time']),int(not any('sched' in x['vehicle_id'].lower() for x in v))])
        for v in out['sb'].values():v.sort(key=lambda z:(z[3],z[0]))
    os.remove(p);return out
if __name__=='__main__':
    t=D.date.today().replace(day=1);M=[];d=D.date(2020,1,1)
    while d<t:M.append(d.isoformat()[:7]);d=(d+D.timedelta(32)).replace(day=1)
    M=sys.argv[1:] or sorted((m for m in M if not os.path.exists(f'{O}{m}.json')),reverse=True)
    for m in M:
        if time.time()>STOP:break
        x=month(m)
        if not x:print(m,'not posted');continue
        if m>='2022-01' and not x['sb'] and m>=(t-D.timedelta(40)).isoformat()[:7]:print(m,'actual times not posted yet');continue
        json.dump(x,open(f'{O}{m}.json','w'),separators=(',',':'));print(m,'days with arrivals',len(x['sb']),'trips',sum(map(len,x['sb'].values())),'scheduled a day',[len(p) for p in x['ps']][:6],'Golden Gate',[len(p) for p in x['pg']][:6],flush=True);save(f'Add ferry times for {m}')
