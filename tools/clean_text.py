"""Takes personal details out of minutes and reports before they are published here."""
import re,hashlib
T='[removed: contact detail]';HT='[removed: personal health detail, see original]'
PH=re.compile(r'(?<![\d.])(?:\+?1[-. ])?\(?\d{3}\)?[-. ]{1,2}\d{3}[-. ]\d{4}(?![\d])');EM=re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+')
OK=re.compile(r'(\.gov|\.mil|sfmx\.org|govdelivery\.com|bopc\.ca|ca\.goy)$',re.I)
# Private street addresses, stored as hashes so this public file does not list them.
AH={'916255175c9426b7', '80373b77855ebfce', '170c58867879d8c6', '3f890b43db090760', '09803c19b1a64998', 'ec7572a1f0ad4ebb', '651f766a154a7c14', '82428b5c2e6905e7', 'ea020fc699ff460f', '5bddf50de0d00557', 'e7df4af1f0ac03a3', '020c36930f995af6', '98102a8f5abf7f4c'}
AD=re.compile(r'(?<!\d)(\d{2,5} [A-Z][a-z]+)( [A-Z][a-z]+)?[^\n]{0,60}')
DB=re.compile(r'(Date of Birth|\bDOB\b)[^\n]{0,20}',re.I)
MED=re.compile(r"\b(NFFD|AFMR|AMFR|not[- ]fit[- ]for[- ]duty|non-fit|unfit for duty|absent for medical|surger\w+|surgical|recuperat\w+|recovering|continues to recover|illness|rotator|physical therapy|disabilit\w+|injur\w+|hospital\w*|cancer|heart attack|stroke|broken (?:ankle|leg|arm|wrist|hip|rib)\w*|medical (?:leave|condition|disability|reasons)|diagnos\w+|sleep apnea|passed away after|treated for|physician|knee|shoulder|ankle|laceration|fracture\w*|sprain\w*|thyroid|heart|condition not related|unavailable for assignment|FFD|treated)\b",re.I)
PR=re.compile(r'^\s*(He|She|His|Her|The injury|It)\b');P2=re.compile(r'\b(surg|injur|recover|expect|return|undergo|NFFD|AFMR|cast|therap|treat|knee|ankle|foot|leg|back|home|doctor|hospital|walk|diagnos)',re.I);LB=re.compile(r'(NFFD|AFMR|AMFR|not[- ]fit[- ]for[- ]duty|medical reasons|disability)[^.]{0,60}:\s*$',re.I);NM=re.compile(r"\b(?:C[a@]p[tl]ains?|Capts?\.?|Trainees?|Pilots?)[,']?\s+(?!Agent|Fitness|Commission|Board|Trainee|Evaluation|Boat|Medical|Physical|Power|Ladder|Safety|Continuing|Training|Pension|Not|Absent)(?:[A-Z][a-z']+|[A-Z]\.)")
AB=re.compile(r'\b(Capts?|Mr|Ms|Mrs|Dr|Jr|Sr|St|No|vs|[A-Z])\.\s*$')
def sents(s):
  o=[];a=0
  for m in re.finditer(r'(?<=[.;:!?])\s+(?=[A-Z0-9\u2022(•])|\n\s*\n|\n(?=\s*(?:[\u2022\uf0b7•o-]|\d+[.)])\s)',s):
    if AB.search(s[max(0,m.start()-8):m.start()]) and '\n\n' not in m[0]:continue
    o.append((a,m.start()));a=m.start()
  return o+[(a,len(s))]
def clean(s,board,n):
  def e(m):
    if OK.search(m[0].rstrip('.')):return m[0]
    n['email']+=1;return T
  s=EM.sub(e,s)
  for k,r in(('phone',PH),('birth date',DB)):
    s,c=r.subn(T,s);n[k]+=c
  def ad(m):
    if any(hashlib.sha256(x.encode()).hexdigest()[:16] in AH for x in (m[1],m[1]+(m[2] or ''))):
      n['address']+=1;return T
    return m[0]
  s=AD.sub(ad,s)
  s,c=re.subn(r'[A-Z][a-z]+ [A-Z][a-z]+(?=\s*<\s*>)','[removed]',s);n['name']+=c
  if board is not None:
    o=[];prev=lab=False
    for a,b in sents(s):
      z=s[a:b];h=len(z)<1500 and not re.search(r'crew ?member|seaman|passenger',z) and ((MED.search(z) and NM.search(z)) or (prev and PR.search(z) and P2.search(z)) or (lab and NM.search(z)));lab=bool(LB.search(z)) or (lab and bool(h) and not z.rstrip().endswith('.'));prev=bool(h)
      if h:
        n['health']+=1;w=re.match(r'\s*',z)[0];o.append((w or ' ')+HT)
        if board is not True:board.append(re.sub(r'\s+',' ',z)[:170])
      else:o.append(z)
    s=''.join(o)
  return s
