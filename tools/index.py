"""Builds the search index in minutes/index/ that minutes.html reads.
  python tools/index.py          only files added or changed since the main index (weekly job)
  python tools/index.py --all    rebuild everything (rarely needed; adds about 10 MB to the project's history)
The index has two parts with the same layout: 'base' (large, fixed) and 'new' (small, rebuilt each week)."""
import csv,hashlib,json,os,re,shutil,sys,collections
R=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'minutes');O=R+'/index'
STOP=set('the of and to in a is for that on be as by with at are or was from this it an will not have has were which been their its he she they we i s t if but there all no so can may would any other than these those such had also our into do does'.split())
TK=re.compile(r"[a-z0-9]+(?:['\u2019][a-z]+)?")
def words(t):
  t=re.sub(r'\[removed[^\]]*\]',' ',t);t=re.sub(r'([a-z])-\n\s*([a-z])',r'\1\2',t)
  return [re.split("['\u2019]",w)[0] for w in TK.findall(t.lower())]
def vint(n,o):
  while n>127:o.append(n&127|128);n>>=7
  o.append(n)
def docs():
  for s in('hsc','bopc'):
    for r in csv.DictReader(open(f'{R}/{s}/index.csv',newline='',encoding='utf-8-sig')):
      f=r['Text file']
      if not f or r.get('Status','OK')!='OK' or not os.path.exists(f'{R}/{s}/{f}'):continue
      b=open(f'{R}/{s}/{f}',encoding='utf8').read();h=hashlib.md5(b.encode()).hexdigest()[:8]
      if s=='hsc':m=[0,r['Month'],'Committee minutes','']
      else:
        t='' if re.match(r'Board Minutes c\d|\d+/\d+/\d+ Minutes$',r['Title']) else re.sub(r'\s+',' ',r['Title'].replace('_',' '))[:110];m=[1,r['Date'],r['Type'],t]
      yield m+[f'{s}/{f}',r['Source'],h],b
def build(name,L,shards):
  D=[];P=collections.defaultdict(list);pg=0
  for m,b in L:
    q=re.split(r'=== PAGE (\d+) ===\n?',b)[1:];n=dict(zip(map(int,q[::2]),q[1::2]));ps=[n.get(i,'') for i in range(1,max(n,default=0)+1)];D.append(m+[pg,len(ps)])
    for t in ps:
      w=collections.defaultdict(list)
      for i,x in enumerate(words(t)):
        if x not in STOP and len(x)<=28:w[x].append(i)
      for x,q in w.items():P[x].append((pg,q))
      pg+=1
  # words seen on one page only are kept unless they look like scanning noise
  T=sorted(x for x,v in P.items() if len(v)>1 or (len(x)>2 and (x.isdigit() or (re.search('[aeiouy]',x) and not re.search(r'[a-z]\d|\d[a-z]|(.)\1\1|[^aeiouy\d]{6}',x)))))
  enc=[]
  for x in T:
    o=bytearray();vint(len(P[x]),o);last=0
    for p,q in P[x]:
      vint(p-last,o);last=p;vint(len(q),o);z=0
      for i in q:vint(i-z,o);z=i
    enc.append(o)
  d=f'{O}/{name}';shutil.rmtree(d,ignore_errors=True);os.makedirs(d);tot=sum(map(len,enc));cap=max(1,tot/shards);S=[];cur=bytearray();st=0
  for i,o in enumerate(enc):
    if cur and len(cur)+len(o)>cap*1.15:open(f'{d}/{len(S)}.bin','wb').write(cur);S.append(st);cur=bytearray();st=i
    vint(len(o),cur);cur+=o
  if enc:open(f'{d}/{len(S)}.bin','wb').write(cur);S.append(st)
  open(d+'/words.txt','w').write('\n'.join(T));return dict(docs=D,starts=S,pages=pg,words=len(T)),tot
def main():
  A=list(docs());bp=O+'/base.json'
  if '--all' in sys.argv or not os.path.exists(bp):
    shutil.rmtree(O,ignore_errors=True);os.makedirs(O);j,t=build('base',A,110);j['v']=hashlib.md5(json.dumps(j).encode()).hexdigest()[:8];json.dump(j,open(bp,'w'),separators=(',',':'));print('base',len(j['docs']),'files',j['pages'],'pages',j['words'],'words',t//1000,'KB')
  B=json.load(open(bp));have={d[4]:d[6] for d in B['docs']};now={m[4]:m[6] for m,_ in A}
  N=[(m,b) for m,b in A if have.get(m[4])!=m[6]];gone=[i for i,d in enumerate(B['docs']) if now.get(d[4])!=d[6]]
  j,t=build('new',N,max(1,min(12,len(N)//12+1)));j['gone']=gone;j['v']=hashlib.md5(json.dumps(j).encode()).hexdigest()[:8];json.dump(j,open(O+'/new.json','w'),separators=(',',':'))
  print('new',len(N),'files; replaced or removed',len(gone))
main()
