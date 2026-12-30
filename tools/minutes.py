"""Weekly: add new Harbor Safety Committee minutes and Board of Pilot Commissioners files to minutes/.
Text only; every entry links to the original PDF. Personal details are removed first (clean_text.py).
One source failing does not stop the other. The run fails at the end so that GitHub sends an email."""
import csv,collections,datetime as dt,glob,hashlib,html,os,re,subprocess as sp,sys,tempfile,time
from urllib.parse import urljoin,unquote
import requests
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from clean_text import clean
R=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'minutes')
S=requests.Session();S.headers['User-Agent']='Mozilla/5.0 (compatible; bay-conditions weekly update; +https://github.com/scotthumphrey-alt/bay-conditions)'
CAP=int(os.environ.get('CAP','250'));DRY='--dry' in sys.argv;log=[];n=collections.Counter()
def get(u,**k):
  e=None
  for i in range(3):
    try:
      r=S.get(u,timeout=90,**k);time.sleep(1.5)
      if r.status_code<500 and r.status_code!=429:return r
      e=f'{r.status_code} from {u}'
    except requests.RequestException as x:e=x
    time.sleep(30*(i+1))
  raise RuntimeError(e)
def pages(b):
  with tempfile.TemporaryDirectory() as d:
    f=d+'/a.pdf';open(f,'wb').write(b)
    P=sp.run(['pdftotext','-layout',f,'-'],capture_output=True,timeout=180,check=True).stdout.decode('utf8','ignore').split('\f')[:-1];oc=0
    for i,t in enumerate(P):
      if len(t.split())>=25:continue
      sp.run(['pdftoppm','-r','200','-gray','-f',str(i+1),'-l',str(i+1),f,d+'/p'],capture_output=True,timeout=120)
      for g in glob.glob(d+'/p*'):
        try:x=sp.run(['tesseract',g,'-'],capture_output=True,timeout=180).stdout.decode('utf8','ignore')
        except sp.TimeoutExpired:x=''
        os.remove(g)
        if len(x.split())>len(t.split()):P[i]=x;oc+=1
  return P,oc
def body(P):return ''.join(f'\n=== PAGE {i+1} ===\n{t}' for i,t in enumerate(P))
def read(p):
  with open(p,newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def save(p,rows):
  with open(p+'.new','w',newline='') as f:c=csv.DictWriter(f,rows[0].keys());c.writeheader();c.writerows(rows)
  os.replace(p+'.new',p)
def links(u):
  r=get(u)
  if r.status_code==404:return None
  if r.status_code!=200:raise RuntimeError(f'{r.status_code} from {u}')
  return [(urljoin(u,html.unescape(h)).split('#')[0],re.sub(r'\s+',' ',re.sub('<[^>]+>','',html.unescape(t))).strip()) for h,t in re.findall(r'<a\b[^>]*?href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',r.text,re.S|re.I)]
def hsc():
  p=R+'/hsc/index.csv';I={r['Month']:r for r in read(p)};y=dt.date.today().year;found=0
  for Y in (y-1,y):
    L=links(f'https://www.sfmx.org/news/{Y}-hsc-meeting-minutes')
    for u,t in L or []:
      f=unquote(u.split('/')[-1]);m=re.search(rf'(?<!\d)(\d\d)-{Y}|{Y}-(\d\d)(?!\d)',f)
      if not re.search(r'\.pdf$',u,re.I) or 'minute' not in f.lower() or not m:continue
      found+=1;k=f'{Y}-{m[1] or m[2]}';old=I.get(k)
      if old and (old['Source']==u or ('draft' in f.lower() and 'draft' not in old['Source'].lower())):continue
      if DRY:log.append(f'would add HSC {k} {u}');continue
      r=get(u)
      if r.content[:4]!=b'%PDF':log.append(f'HSC {k}: link does not open as a PDF: {u}');continue
      P,oc=pages(r.content);P=[clean(x,None,n) for x in P]
      open(f'{R}/hsc/text/{k}.txt','w').write(f'SOURCE: {u}\nTITLE: Harbor Safety Committee minutes and attachments, {k}\n'+body(P))
      I[k]={'Month':k,'Pages':len(P),'Scanned pages':oc,'Words':sum(len(x.split()) for x in P),'Text file':f'text/{k}.txt','Source':u}
      log.append(f"HSC {k} {'replaced' if old else 'added'}, {len(P)} pages");save(p,[I[q] for q in sorted(I)])
  if not found:raise RuntimeError('sfmx.org listed no minutes for this year or last; the page may have moved')
MN={m:i+1 for i,m in enumerate('january february march april may june july august september october november december'.split())}
def date(u,t,pg):
  a=unquote(u.split('/')[-1])
  for s in (a,t,pg):
    m=re.search(r'(?<!\d)(20[012]\d)[-_ ]?(0[1-9]|1[0-2])[-_ ]?([0-3]\d)(?!\d)',s)
    if m:return '-'.join(m.groups())
    m=re.search(r'(?<!\d)(\d{1,2})[-/.](\d{1,2})[-/.](20\d\d|[012]\d)(?!\d)',s)
    if m and 1<=int(m[1])<=12:return f"{'20'+m[3] if len(m[3])==2 else m[3]}-{int(m[1]):02d}-{int(m[2]):02d}"
    m=re.search('('+'|'.join(MN)+r')-(\d{1,2})-(20\d\d)',s)
    if m:return f'{m[3]}-{MN[m[1]]:02d}-{int(m[2]):02d}'
    m=re.search(r'(?<!\d)(20[012]\d)(?!\d)',s)
    if m and s is not pg:return m[1]
  return ''
def kind(u,t,pg):
  x=re.sub('[_-]',' ',(unquote(u.split('/')[-1])+' '+t).lower())
  if 'minute' in x:return 'Board minutes' if pg.endswith('.gov/meetings/') or ('board' in x and not re.search('finance|committee|advisory',x)) else 'Committee minutes'
  if re.search(r'\birc\b|incident',x):return 'Incident review'
  if 'transparency' in pg and re.search(r'20\d\d full report',x):return 'Annual report'
  if 'port agent' in x:return 'Port agent report'
  if 'uscg' in x or 'hsc report' in x:return 'Coast Guard report'
  if 'agenda' in x and 'item' not in x:return 'Agenda'
  return 'Other'
HELD='Withheld (accessibility review)'
def bopc():
  p=R+'/bopc/index.csv';I=read(p);by={r['Source']:r for r in I};sm=get('https://bopc.ca.gov/sitemap.xml').text
  E=re.findall(r'<loc>(.*?)</loc>\s*<lastmod>(\d{4}-\d\d-\d\d)',sm)
  if len(E)<50:raise RuntimeError('bopc.ca.gov site list looks wrong')
  cut=str(dt.date.today()-dt.timedelta(days=int(os.environ.get('DAYS','45'))));new={}
  for pg,mod in E:
    pg=html.unescape(pg)
    if mod<cut and not re.search(r'\.gov/(meetings|transparency-resources|finance|fitness)/$',pg):continue
    for u,t in links(pg) or []:
      if 'bopc.ca.gov' in u and re.search(r'/uploads/.*\.pdf$',u,re.I) and u not in by:new.setdefault(u,(t,pg))
  todo=[(u,t,pg,None) for u,(t,pg) in new.items()]
  # Files that the Board had taken offline: check a quarter of them each week, slowly, and stop if the site asks us to
  wk=dt.date.today().isocalendar()[1]%4;H=[r for r in I if r['Status']==HELD and int(hashlib.md5(r['Source'].encode()).hexdigest(),16)%4==wk]
  for c,r in enumerate(H):
    q=S.head(r['Source'],timeout=60,allow_redirects=True);time.sleep(2.5)
    if q.status_code in(403,429):log.append(f'BOPC: site asked us to slow down; checked {c} of {len(H)} offline files, the rest wait');time.sleep(60);break
    if q.status_code==200 and 'pdf' in q.headers.get('content-type',''):todo.append((r['Source'],r['Title'],r['Found on'],r))
  log.append(f'BOPC: {len(new)} new links, {len(todo)-len(new)} withheld files now open')
  if DRY:log.extend(f'would add {x[0]}' for x in todo[:40]);return
  if len(todo)>CAP:log.append(f'taking the first {CAP}; the rest follow next week')
  try:
    for u,t,pg,row in todo[:CAP]:
      try:
        r=get(u);d=date(u,t,pg);K=kind(u,t,pg);i=hashlib.md5(u.encode()).hexdigest()[:8]
        z=dict(row) if row else {'Date':d,'Type':K,'Title':re.sub(r'\[removed.*','(title withheld)',clean(t,[],n)),'Status':'','Pages':'','Scanned pages':'','Words':'','Text file':'','Source':u,'Found on':pg}
        if b'%PDF' not in r.content[:1024]:z['Status']=HELD if b'being assessed for compliance' in r.content else f'Missing ({r.status_code})'
        else:
          P,oc=pages(r.content);P=[clean(x,None if z['Type']=='Incident review' else [],n) for x in P];tf=re.sub(r'[^\w.-]+','_',f"{z['Date'] or 'undated'}_{z['Type']}_{i}.txt")
          open(f'{R}/bopc/text/{tf}','w').write(f"SOURCE: {u}\nTITLE: {z['Title']}\n"+body(P))
          z.update({'Status':'OK','Pages':len(P),'Scanned pages':oc or '','Words':sum(len(x.split()) for x in P),'Text file':'text/'+tf});log.append(f"BOPC added {z['Date']} {z['Type']}")
        if z['Status'].startswith('Missing'):log.append(f'BOPC link does not open: {u}');continue
        if row:row.update(z)
        else:I.append(z)
      except (sp.SubprocessError,OSError) as x:log.append(f'BOPC could not read {u}: {type(x).__name__}')
  finally:
    I.sort(key=lambda r:(r['Type'],r['Date']));save(p,I)
bad=0
for name,f in(('Harbor Safety Committee',hsc),('Board of Pilot Commissioners',bopc)):
  try:f()
  except Exception as x:bad=1;log.append(f'FAILED {name}: {type(x).__name__}: {x}')
print('\n'.join(log) or 'Nothing new');print('removed',dict(n));sys.exit(bad)
