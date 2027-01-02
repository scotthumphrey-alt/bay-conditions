"""One short ferry record a day for the website, from the files in data/ferries. Writes data/ferries/days.json:
  {from, to: days with SF Bay Ferry records, d: {date: {s:[trips, late, normal late %, hour delays began or 0], h:1 on a holiday,
   g:[trips checked, no boat seen], c:[Golden Gate trips seen, normal number], a:[Alcatraz departures, normal number], w:[[cause, title, link], ...] rider alerts}}}
Late is more than 5 minutes after the scheduled arrival. Left out on purpose: the Oakland Alameda Water Shuttle (its tracking often fails), months when 511 recorded few trips, days when ship positions have holes, and Golden Gate trips that do not normally match the timetable."""
import collections, datetime as D, glob, json, re, statistics as S
B='data/ferries/';day=D.date.fromisoformat
def holidays(y):
    A=D.date;nth=lambda m,w,n:(lambda f:f+D.timedelta((w-f.weekday())%7+7*(n-1)))(A(y,m,1));mem=(lambda e:e-D.timedelta(e.weekday()))(A(y,5,31));tg=nth(11,3,4)
    return {h.isoformat() for h in(A(y,1,1),A(y,1,2) if A(y,1,1).weekday()==6 else A(y,1,1),nth(1,0,3),nth(2,0,3),mem,A(y,6,19),A(y,7,4),A(y,7,3) if A(y,7,4).weekday()==5 else A(y,7,4),A(y,7,5) if A(y,7,4).weekday()==6 else A(y,7,4),nth(9,0,1),nth(10,0,2),A(y,11,11),tg,tg+D.timedelta(1),A(y,12,24),A(y,12,25),A(y,12,31))}
H=set().union(*map(holidays,range(2015,D.date.today().year+1)));we=lambda d:day(d).weekday()>=5
N=lambda s:next((v for k,v in(('Larkspur','LK'),('San Francisco','SF'),('Sausalito','SA'),('Tiburon','TI'),('Angel','AI')) if s.startswith(k)),None)
O=collections.defaultdict(dict);sched={}
# SF Bay Ferry
R={}
for f in sorted(glob.glob(B+'times/20*.json')):
    m=json.load(open(f))
    for d,i in m['dg'].items():sched[d]=m['pg'][i]
    for d,L in m['sb'].items():
        L=[t for t in L if t[0] not in('OAS','OPL') and t[6] is not None];n=sum(1 for r in m['ps'][m['ds'][d]] if r[0] not in('OAS','OPL')) if d in m['ds'] else len(L)
        if len(L)>=25 and len(L)>=.6*n:R[d]=L
pct=lambda L:sum(t[6]-t[4]>5 for t in L)/len(L)
norm=collections.defaultdict(list)
for d,L in R.items():
    if d not in H:norm[d[:4],we(d)].append(pct(L))
for d,L in R.items():
    if d in H:O[d]['h']=1;continue
    late=[t[3] for t in L if t[6]-t[4]>5];h=0
    if len(late)>=8 and len(late)>=.12*len(L):
        # the hour delays began, if the earlier trips were nearly all on time
        for k in range(20,9,-1):
            a=[t for t in L if t[3]<60*k]
            if len(a)>=10 and sum(t[3]<60*k and t[6]-t[4]>5 for t in L)<=.1*len(late):h=k;break
    O[d]['s']=[len(L),len(late),round(100*S.median(norm[d[:4],we(d)])),h]
# Golden Gate and Alcatraz, from ship positions
T={}
for f in sorted(glob.glob(B+'tracks/20*.json')):T.update({d:v for d,v in json.load(open(f)).items() if v})
qr=lambda d:(d[:4],(int(d[5:7])%12)//3);slot=collections.defaultdict(lambda:[0,0]);see={}
for d,v in T.items():
    if d in H or d not in sched:continue
    for r,a,b,dp,ar in sched[d]:
        a,b=N(a),N(b)
        if not a or not b or any(x<ar+25 and y>dp-25 for x,y in v['holes']):continue
        ok=any(x[0]==a and x[1]==b and abs(x[2]-dp)<=25 for x in v['gg']);k=(qr(d),we(d),a,b,dp);slot[k][0]+=ok;slot[k][1]+=1;see.setdefault(d,[]).append((k,ok))
season=lambda d:(d[:4],'04'<=d[5:7]<='10',we(d));cg=collections.defaultdict(list);ca=collections.defaultdict(list)
whole=lambda v:not any(x<1200 and y>360 for x,y in v['holes'])
al=lambda v:sum(x[0]=='P33' and x[1]=='AZ' for x in v['al'])
for d,v in T.items():
    if d not in H and whole(v):cg[season(d)].append(len(v['gg']));ca[season(d)[:2]].append(al(v))
for d,v in T.items():
    if d in H:O[d]['h']=1;continue
    g=[(k,ok) for k,ok in see.get(d,[]) if slot[k][1]>=4 and slot[k][0]-ok>=.8*(slot[k][1]-1)]
    if len(g)>=12 and len(g)>=.6*len(see[d]):O[d]['g']=[len(g),sum(not ok for _,ok in g)]
    elif whole(v) and len(cg[season(d)])>=5 and S.median(cg[season(d)])>=15:O[d]['c']=[len(v['gg']),round(S.median(cg[season(d)]))]
    if whole(v) and len(ca[season(d)[:2]])>=5 and S.median(ca[season(d)[:2]])>=8:O[d]['a']=[al(v),round(S.median(ca[season(d)[:2]]))]
# rider alerts about weather or tides, on the day they are for
for a in json.load(open(B+'alerts.json'))['a']:
    c=[x for x in a[5] if x in('weather','tide')]
    if not c:continue
    for m,q in re.findall(r'\b(\d{1,2})/(\d{1,2})\b',a[3])[:1]:
        y=int(a[0][:4])+(int(m)==1 and a[0][5:7]=='12')
        try:d=D.date(y,int(m),int(q)).isoformat()
        except ValueError:continue
        w=O[d].setdefault('w',[])
        if all(x[1]!=a[3] for x in w):w.append([c[0],a[3],a[6]])
o={'from':min(R),'to':max(R),'tracks':[min(T),max(T)],'d':dict(sorted(O.items()))}
json.dump(o,open(B+'days.json','w'),separators=(',',':'),ensure_ascii=False);print(len(R),'SF Bay Ferry days',o['from'],o['to'],'|',sum('g' in v for v in O.values()),'by timetable',sum('c' in v for v in O.values()),'by count',sum('a' in v for v in O.values()),'Alcatraz',sum('w' in v for v in O.values()),'alert days')
if __name__=='__main__':
    for d in('2023-03-21','2023-03-14','2024-02-04','2026-11-18','2016-03-05','2026-12-29','2023-03-22','2024-12-14','2023-07-04'):print(d,O.get(d))
