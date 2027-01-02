"""Ship positions around the worst hours, for the ship viewer. Source: Marine Cadastre AIS (NOAA and BOEM), one file a day for the whole country.
data/ships/wanted.json lists the hours each place needs (hour 0 = January 1, 2010, 08:00 UTC). For each Bay date this writes data/ships/YYYY-MM-DD.json:
  b first minute (Unix minutes), w windows covered [[from,to],...] in minutes after b, v ships: [kind, length m, beam m, draft m, minutes, lat, lon, knots x10, course, heading, type code, cargo code, status]
  status is [minute, code, minute, code, ...], one pair each time it changed, minutes as above (not steps). All are plain AIS codes (-1 = blank); ships.js turns them into words. The source has no destination or ETA.
For the same dates, and the ordinary days in data/ferries/tracks/ordinary.json, it also saves ferry trips (see ferry_tracks.py).
Minutes, lat and lon are steps from the one before (lat and lon in 0.00001 degree). Names, MMSI, IMO and call signs are never saved.
Usage: python tools/ships.py [YYYY-MM-DD ...]   with no dates, it works through the list and can be stopped and restarted."""
import collections, csv, datetime as D, io, json, math, multiprocessing, os, subprocess, sys, tempfile, time, zipfile
from zoneinfo import ZoneInfo
import requests, zstandard
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import ferry_tracks
O='data/ships/';H0=D.datetime(2010,1,1,8,tzinfo=D.timezone.utc);PT=ZoneInfo('America/Los_Angeles');STOP=time.time()+60*float(os.environ.get('MINUTES','320'))
BEFORE=dict(sb=90,gg=90,bb=90,oh=90,a9=90,ss=90,pr=90,dp=150,cb=150,am=180,up=180,pc=180,pi=210);AFTER=60
BOX=(37.60,38.20,-122.92,-121.72)
# files before 2018 use these older ship type codes
OLD={1001:30,1002:30,1003:70,1004:70,1012:60,1013:60,1014:60,1015:60,1016:70,1017:80,1019:37,1023:80,1024:80,1025:31}
def kind(t):
    return 'cargo' if 70<=t<80 else 'tanker' if 80<=t<90 else 'passenger' if 60<=t<70 else 'tug' if t in(31,32,52) else 'pilot' if t==50 else 'fishing' if t==30 else 'government' if t in(35,51,53,54,55,58) else 'other'
def num(x,d=0.0):
    try:return float(x)
    except (TypeError,ValueError):return d
_c={}
def utcday(d):
    """Every position in the Bay that UTC day: {ship: [(minute, lat, lon, knots, course, heading)]} and the ships' particulars"""
    if d in _c:return _c[d]
    u=[f'https://noaaocm.blob.core.windows.net/ais/csv2/csv{d:%Y}/ais-{d:%Y-%m-%d}.csv.zst',f'https://coast.noaa.gov/htdata/CMSP/AISDataHandler/{d:%Y}/AIS_{d:%Y_%m_%d}.zip'];P=collections.defaultdict(list);I={};ok=False
    for url in u:
        for k in range(3):
            try:
                with tempfile.NamedTemporaryFile() as f:
                    with requests.get(url,stream=True,timeout=120) as r:
                        if r.status_code==404:break
                        r.raise_for_status()
                        for b in r.iter_content(1<<20):f.write(b)
                    f.flush();f.seek(0)
                    if url.endswith('zip'):Z=zipfile.ZipFile(f);raw=Z.open(next(n for n in Z.namelist() if n.lower().endswith('.csv')))
                    else:raw=zstandard.ZstdDecompressor().stream_reader(f,read_across_frames=True)
                    P.clear();I.clear();T=io.TextIOWrapper(raw,encoding='utf-8',errors='replace',newline='')
                    h=[x.strip().lower().replace('_','') for x in T.readline().split(',')];c={n:h.index(n) for n in h};la,lo=c.get('lat',c.get('latitude')),c.get('lon',c.get('longitude'));m=max(la,lo);g=lambda p,n:p[c[n]] if n in c and c[n]<len(p) else ''
                    for l in T:
                        q=l.split(',',m+1)
                        try:
                            y=float(q[la])
                            if not BOX[0]<y<BOX[1]:continue
                            x=float(q[lo])
                            if not BOX[2]<x<BOX[3]:continue
                        except (ValueError,IndexError):continue
                        p=next(csv.reader([l]));s=g(p,'mmsi');t=D.datetime.fromisoformat(g(p,'basedatetime').replace('Z','')).replace(tzinfo=D.timezone.utc);P[s].append((t.timestamp()/60,y,x,num(g(p,'sog')),num(g(p,'cog'),360),num(g(p,'heading'),511),int(num(g(p,'status'),-1)),g(p,'transceiver').strip()[:1] or g(p,'transceiverclass').strip()[:1]))
                        ty,L,W,dr,cg=(num(g(p,n)) for n in('vesseltype','length','width','draft','cargo'));ty=OLD.get(int(ty),ty);o=I.setdefault(s,[0,0,0,0,0])
                        for i,v in enumerate((ty,L,W,dr,cg)):
                            if v:o[i]=v
                ok=True;break
            except (requests.RequestException,zipfile.BadZipFile,zstandard.ZstdError,OSError) as e:print(d,type(e).__name__,flush=True);time.sleep(20*(k+1))
        if ok:break
    _c[d]=(P,I) if ok else None
    for k in list(_c)[:-3]:del _c[k]   # keep the three loaded last
    return _c[d]
FT=111200.0;KX=math.cos(math.radians(37.85))
dist=lambda a,b:math.hypot((a[1]-b[1])*FT,(a[2]-b[2])*FT*KX)
def thin(p):
    """Drop points that a straight line between their neighbors already shows"""
    o=[p[0]];i=0
    while i<len(p)-1:
        j=i+1
        while j+1<len(p) and p[j+1][0]-p[i][0]<=12 and p[j+1][0]-p[j][0]<=5:
            a,b=p[i],p[j+1];good=True
            for q in p[i+1:j+1]:
                f=(q[0]-a[0])/(b[0]-a[0]);e=(0,a[1]+f*(b[1]-a[1]),a[2]+f*(b[2]-a[2]))
                if dist(q,e)>12 or abs(q[3]-(a[3]+f*(b[3]-a[3])))>.6 or (q[3]>1 and abs((q[4]-a[4]+180)%360-180)>12):good=False;break
            if not good:break
            j+=1
        o.append(p[j]);i=j
    return o
def build(day,hours):
    W=sorted((int((H0+D.timedelta(hours=i)).timestamp()//60)-b,int((H0+D.timedelta(hours=i)).timestamp()//60)+AFTER) for i,b in hours.items());M=[]
    for a,b in W:
        if M and a<=M[-1][1]:M[-1][1]=max(M[-1][1],b)
        else:M.append([a,b])
    days=sorted({D.datetime.fromtimestamp(t*60,D.timezone.utc).date() for a,b in M for t in(a,b)});R=[utcday(d) for d in days]
    if all(r is None for r in R):return None
    b0=M[0][0];V=[];ids={s for r in R if r for s in r[0]}
    for s in ids:
        ty,L,B,dr,cg=next((r[1][s] for r in R if r and s in r[1]),[0,0,0,0,0]);k=kind(int(ty));p=sorted({q[0]:q for r in R if r for q in r[0].get(s,[]) if any(a-2<=q[0]<=b+2 for a,b in M)}.values())
        # drop stray jumps, faster than 50 knots both ways
        p=[q for i,q in enumerate(p) if not(0<i<len(p)-1 and dist(q,p[i-1])>1543*max(.5,q[0]-p[i-1][0]) and dist(q,p[i+1])>1543*max(.5,p[i+1][0]-q[0]))]
        if len(p)<3 or (k=='other' and L<20) or (ty in(36,37) and L<30):continue
        mv=max(dist(p[0],q) for q in p)
        if L<50 and mv<200:continue   # small craft that stayed tied up
        ns=[]
        for q in p:
            if not ns or q[6]!=ns[-1]:ns+=[round((q[0]-b0)*10),q[6]]
        out=[];seg=[p[0]]
        for a,q in zip(p,p[1:]):
            if q[0]-a[0]>12:out+=thin(seg);seg=[q]
            else:seg.append(q)
        out+=thin(seg);t=[round((q[0]-b0)*10) for q in out];la=[round(q[1]*1e5) for q in out];lo=[round(q[2]*1e5) for q in out];st=lambda v:[v[0]]+[y-x for x,y in zip(v,v[1:])]
        V.append([k,round(L),round(B),round(dr,1),st(t),st(la),st(lo),[round(q[3]*10) if q[3]<80 else 0 for q in out],[round(q[4])%360 for q in out],[round(q[5]) if q[5]<360 else -1 for q in out],int(ty),int(cg),ns])
    V.sort(key=lambda v:(-v[1],v[0],v[5][0]));return {'b':b0,'w':[[a-b0,b-b0] for a,b in M],'v':V}
def one(a):
    d,hours,fer=a
    try:
        r=build(d,hours) if hours else None;f=None
        if fer:
            x=D.date.fromisoformat(d);u,v=utcday(x),utcday(x+D.timedelta(1))
            if u and v:f=ferry_tracks.local(x,ferry_tracks.docks(u[0]),ferry_tracks.docks(v[0]))
        return d,r,f,None
    except Exception as e:return d,None,None,f'{type(e).__name__} {e}'
def main():
    w=json.load(open(O+'wanted.json'));need=collections.defaultdict(dict);cnt=collections.Counter()
    for p,L in w.items():
        for i in L:d=(H0+D.timedelta(hours=i)).astimezone(PT).date().isoformat();need[d][i]=max(need[d].get(i,0),BEFORE[p]);cnt[d]+=1
    ix=json.load(open(O+'index.json')) if os.path.exists(O+'index.json') else {'d':{},'none':[]};arg=sys.argv[1:];FY=ferry_tracks.load();fer={*need,*json.load(open(ferry_tracks.O+'ordinary.json'))}
    last=(D.date.today()-D.timedelta(200)).isoformat();done={d for y in FY.values() for d in y};todo=arg or [d for d in {*need,*fer} if (d not in ix['none'] or d>last) and ((d in need and d not in ix.get('codes',[])) or (d in fer and d not in done))]
    def save():
        ferry_tracks.store(FY)
        with open(O+'index.json','w') as f:json.dump(ix,f,separators=(',',':'),sort_keys=True)
        if os.environ.get('GITHUB_ACTIONS'):
            subprocess.run(['git','add',O,ferry_tracks.O],check=True)
            if subprocess.run(['git','diff','--cached','--quiet']).returncode:
                subprocess.run(['git','commit','-qm','Add ship positions'],check=True)
                for k in range(5):
                    try:subprocess.run(['git','pull','-q','--rebase'],check=True);subprocess.run(['git','push','-q'],check=True);break
                    except subprocess.CalledProcessError:time.sleep(15)
                else:raise SystemExit('could not push')
    n=bad=0;left=len(todo)
    with multiprocessing.Pool(int(os.environ.get('JOBS','4'))) as X:
        for d,r,f,e in X.imap_unordered(one,[(d,dict(need[d]) if d in need else None,d in fer) for d in sorted(todo)],chunksize=6):
            left-=1
            if e:print(d,'skipped:',e,flush=True);bad+=1;continue   # the next monthly run tries again
            if d in need:
                if r is None:
                    if d not in ix['none'] and d not in ix['d']:ix['none'].append(d);ix['none'].sort()
                else:
                    with open(f'{O}{d}.json','w') as h:json.dump(r,h,separators=(',',':'))
                    ix['d'][d]=[[r['b']+a,r['b']+b] for a,b in r['w']];ix['none']=[x for x in ix['none'] if x!=d];ix['codes']=sorted({*ix.get('codes',[]),d})
            if f:FY.setdefault(d[:4],{})[d]=f
            n+=1;print(d,r and len(r['v']),'ships; ferry trips',f and (len(f['gg']),len(f['al']),f['holes']),flush=True)
            if n%40==0:save()
            if time.time()>STOP:X.terminate();break
    save()
    if bad>20 and bad>n:raise SystemExit('most dates failed')
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'],'a') as f:f.write(f"more={'true' if left>0 else 'false'}\n")
if __name__=='__main__':main()
