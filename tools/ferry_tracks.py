"""Golden Gate Ferry and Alcatraz ferry trips, worked out from ship positions. Source: Marine Cadastre AIS, one file a day for the whole country, 2015 on.
tools/ships.py runs this while it reads each day, for every date in the ship viewer and for the ordinary days in data/ferries/tracks/ordinary.json. It writes data/ferries/tracks/YYYY.json:
  {date: {gg: [[from, to, departure, arrival], ...], al: [...], holes: [[from, to], ...]}}   minutes after midnight, local
A boat is at a terminal when it is within 0.13 nautical miles of it and slower than 2 knots. holes: times when the source lost nearly every boat in the Bay, so a missing trip there means nothing.
No vessel names or identifiers are saved."""
import collections, datetime as D, json, os
from zoneinfo import ZoneInfo
O='data/ferries/tracks/';PT=ZoneInfo('America/Los_Angeles')
P=dict(LK=(37.9452,-122.5088),SF=(37.7955,-122.3920),SA=(37.8563,-122.4780),TI=(37.8727,-122.4562),AI=(37.8685,-122.4345),P33=(37.8085,-122.4040),AZ=(37.8270,-122.4207))
GG={'LK','SF','SA','TI','AI'};AL={'P33','AZ','AI'}
def docks(pos):
    """From every position in the Bay ({ship: [(minute, lat, lon, knots, course, heading, status, class), ...]}) to stops at terminals, and how many positions came in each 10 minutes"""
    V={};C=collections.Counter()
    for m,L in pos.items():
        v=[]
        for q in L:
            C[int(q[0]//10)]+=1
            if q[3]<2 and q[7]!='B':
                for k,(a,b) in P.items():
                    if abs(a-q[1])<.0022 and ((a-q[1])*60)**2+((b-q[2])*47.4)**2<.0169:v.append((q[0],k));break
        if v:V[m]=v
    return V,C
def local(d,a,b):
    z=D.datetime(d.year,d.month,d.day,tzinfo=PT).timestamp()/60;V=collections.defaultdict(list);S=collections.Counter()
    # clock time, so the two days a year when the clocks change come out right
    off=lambda t:D.datetime.fromtimestamp(t*60,PT).utcoffset().total_seconds()/60;z0=off(z);wall=lambda t:round(t-z+off(t)-z0)
    for v,c in(a,b):
        for m,x in v.items():V[m]+=[(wall(t),p) for t,p in x]
        for k,n in c.items():S[wall(k*10)]+=n
    o=dict(gg=[],al=[],holes=[])
    for m,x in V.items():
        c=[]
        for t,p in sorted(x):
            if not 240<=t<1560:continue
            if c and c[-1][0]==p:c[-1][2]=t
            else:c.append([p,t,t])
        L=[[i[0],j[0],i[2],j[1]] for i,j in zip(c,c[1:]) if 5<=j[1]-i[2]<=100]
        for k,w in(('gg',GG),('al',AL)):
            z=[l for l in L if l[0] in w and l[1] in w and (k=='gg' or 'AZ' in l[:2])]
            if len(z)>1:o[k]+=z
    # holes: 10-minute steps with under 15% of the day's usual number of positions
    u=sorted(S.get(t,0) for t in range(300,1440,10));md=u[len(u)//2]
    for t in range(300,1440,10):
        if S.get(t,0)<.15*md:
            if o['holes'] and o['holes'][-1][1]==t:o['holes'][-1][1]=t+10
            else:o['holes'].append([t,t+10])
    for k in('gg','al'):o[k].sort(key=lambda l:l[2])
    return o
def load():return {f[:4]:json.load(open(O+f)) for f in sorted(os.listdir(O)) if f[:2]=='20'}
def store(Y):
    for y,x in Y.items():
        with open(f'{O}{y}.json','w') as f:json.dump(dict(sorted(x.items())),f,separators=(',',':'))
