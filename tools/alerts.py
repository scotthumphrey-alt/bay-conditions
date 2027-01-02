"""Golden Gate Ferry rider alerts. The agency shows only today's alerts, so this looks several times a day and keeps what it finds.
Writes data/ferries/alerts.json: {"from": first day saved, "a": [[first seen, last seen, routes, title, text, causes, link], ...]}, oldest first.
Also keeps each Alcatraz timetable the National Park Service posts: data/ferries/alcatraz.json."""
import csv, datetime as D, html, io, json, os, re, sys, zipfile
from zoneinfo import ZoneInfo
import requests
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ferry_times_save import save
F='data/ferries/alerts.json';A='data/ferries/alcatraz.json';TODAY=D.datetime.now(ZoneInfo('America/Los_Angeles')).date().isoformat();UA={'User-Agent':'Bay conditions finder (github.com/scotthumphrey-alt/bay-conditions)'}
CAUSE=[('weather',r'weather|storm|wind|fog|swell|rough|waves'),('tide',r'\btides?\b|flood'),('mechanical',r'mechanical|engine|vessel (issue|problem)|equipment'),('maintenance',r'maintenance|repair|dredg'),('crew',r'crew|staff')]
clean=lambda t:re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',re.sub(r'(?s)<(style|script).*?</\1>',' ',t)))).strip()
causes=lambda t:[n for n,p in CAUSE if re.search(p,t,re.I)]
def bulletin(u):
    """An emailed alert: [day sent, title, text]"""
    s=requests.get(u,headers=UA,timeout=60).text;t=clean((re.search(r"(?s)bulletin_subject'?\"?>(.*?)</h1>",s) or [0,''])[1]);b=clean(s);m=re.search(r'sent this bulletin at (\d\d)/(\d\d)/(\d{4}) \d\d:\d\d [AP]M P[SD]T',b)
    if not(t and m):return None
    return [f'{m[3]}-{m[1]}-{m[2]}',t,b[m.end():].split('----')[0].split('For trip-planning')[0].strip()[:900]]
def main():
    o=json.load(open(F)) if os.path.exists(F) else {'from':TODAY,'a':[]};old=json.dumps(o)
    s=requests.get('https://www.goldengate.org/alerts',headers=UA,timeout=60);s.raise_for_status();s=s.text
    if 'service-name' not in s:raise SystemExit('the alerts page has changed')
    new={}
    for part in re.split(r'<div class="service-name">',s)[1:]:
        r=clean(part.split('</div>')[0])
        if r not in('General Ferry Alerts','Larkspur Ferry','Sausalito Ferry','Tiburon Ferry','Angel Island'):continue
        for it in re.findall(r'(?s)<div class="alert-item">(.*?)</div>',part):
            m=re.search(r'(?s)<b>(.*?)</b>',it);t=clean(m[1] if m else it[:200]);x=clean(it[m.end():] if m else it)[:900];l=re.search(r'href="(https?://[^"]+)"',it);z=new.setdefault((t,x),[[],l and l[1] or ''])
            if r not in z[0]:z[0].append(r)
    for (t,x),(r,l) in new.items():
        h=next((a for a in reversed(o['a']) if a[3]==t and a[4]==x and a[1]>=(D.date.fromisoformat(TODAY)-D.timedelta(4)).isoformat()),None)
        if h:h[1]=TODAY;h[2]=r
        else:o['a'].append([TODAY,TODAY,r,t,x,causes(t+' '+x),l])
    for u in sys.argv[1:]:
        b=bulletin(u)
        if b and not any(a[6]==u for a in o['a']):o['a'].append([b[0],b[0],[n for n,k in(('Larkspur Ferry','larkspur'),('Sausalito Ferry','sausalito'),('Tiburon Ferry','tiburon'),('Angel Island','angel island')) if k in (b[1]+b[2]).lower()],b[1],b[2],causes(b[1]+' '+b[2]),u])
    o['a'].sort(key=lambda a:a[0])
    if json.dumps(o)!=old:json.dump(o,open(F,'w'),ensure_ascii=False,indent=0);print(len(o['a']),'alerts saved')
    try:
        Z=zipfile.ZipFile(io.BytesIO(requests.get('https://www.nps.gov/external-resources/gtfs/alca/alcatraz-cruises-ferry.zip',headers=UA,timeout=60).content));R=lambda n:list(csv.DictReader(io.TextIOWrapper(Z.open(n),'utf-8-sig')))
        st={}
        for x in R('stop_times.txt'):st.setdefault(x['trip_id'],[]).append((int(x['stop_sequence']),x['departure_time'][:5]))
        P={x['stop_id']:x['stop_name'] for x in R('stops.txt')};T={}
        for t in R('trips.txt'):T.setdefault(t['service_id'],{}).setdefault(t['trip_headsign'],[]).append(min(st[t['trip_id']])[1])
        q=dict(calendar=R('calendar.txt'),dates=R('calendar_dates.txt'),departures={k:{h:sorted(v) for h,v in x.items()} for k,x in T.items()});k=json.load(open(A)) if os.path.exists(A) else []
        if not k or k[-1]['timetable']!=q:k.append({'seen':TODAY,'timetable':q});json.dump(k,open(A,'w'),ensure_ascii=False,indent=0);print('new Alcatraz timetable')
    except (requests.RequestException,zipfile.BadZipFile,KeyError) as e:print('Alcatraz timetable:',type(e).__name__)
    save('Save ferry alerts')
main()
