"""One line per day of road and bridge events, for the worst-case results. Writes data/traffic/days.json from the monthly files.
w: high wind warnings on Bay bridges and when each was posted. t trees, f floods, s slides, g fog, p poles or wires, c roads with all lanes closed."""
import collections, datetime as D, glob, json, re
from zoneinfo import ZoneInfo
B='data/traffic';K=dict(t=r'downed tree',f=r'flood',s=r'slide',g=r'\bfog',p=r'downed (pole|wire)')
def main():
    ix=json.load(open(f'{B}/index.json'));o=collections.defaultdict(lambda:{'w':{}});R=[]
    for p in sorted(glob.glob(f'{B}/20*.json')):
        for r in json.load(open(p)):
            t=r[1]
            if ix['firstUTC'] and t[:10]>=ix['firstUTC'] and t[:10]>ix['lastLocal']:t=D.datetime.fromisoformat(t+'+00:00').astimezone(ZoneInfo('America/Los_Angeles')).strftime('%Y-%m-%dT%H:%M')
            R.append((t,r))
    for t,r in sorted(R,key=lambda x:x[0]):
        d=o[t[:10]];k=' | '.join(r[4])
        if re.search('wind',k,re.I):
            for b in r[6]:d['w'].setdefault(b,t[11:])
        for a,x in K.items():
            if re.search(x,k,re.I):d[a]=d.get(a,0)+1
        if r[3]=='CHP' and re.search(r'all lanes (closed|blocked)',r[5],re.I):d['c']=d.get('c',0)+1
    with open(f'{B}/days.json','w') as f:json.dump({'from':ix['from'],'to':ix['to'],'d':{k:{a:b for a,b in v.items() if b} for k,v in sorted(o.items()) if any(v.values())}},f,ensure_ascii=False,separators=(',',':'))
if __name__=='__main__':main()
