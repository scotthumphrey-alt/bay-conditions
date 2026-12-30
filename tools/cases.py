"""Pulls the Coast Guard's dated cases out of the Harbor Safety Committee packets, for looking up a date.

Also reads the same Coast Guard reports in the Board of Pilot Commissioners' files, which fill some gaps.
Writes minutes/hsc/cases.json: one row per case: [date, title, text, packet month or link to the report, PDF page, group]
Groups: i = something happened to a vessel, s = spill or sheen,
e = equipment failure, p = paperwork or inspection.
A computer picks these out, so it misses some and can cut a case short. The packet is the record."""
import csv, datetime as d, json, os, re
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'minutes', 'hsc')
MN = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
M = '((?i:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC))[A-Za-z]*'
DT = rf'(\d{{1,2}})(?:\s?[-/&]\s?\d{{1,2}})?\s?-?{M}\.?\s?-?\s?(20\d\d|\d\d)?'
A = re.compile(rf'(?P<t>[A-Z][^\n():;]{{2,95}}?)\s*[-–,]?\s*\(\s?{DT}\s?\)\s*[:\-–.]?\s*')      # Title (04JAN17): text
B = re.compile(rf'(?:^|\n)\s*(?:[\u2022\uf0b7\uf0a7*-]\s*)?{DT}\s*(?P<t>\([^)\n]{{2,40}}\))?\s*[:\-–]\s*', re.I)      # 24MAR17 (LOW): text
PG = re.compile(r'SIGNIFICANT|MARINE CASUALT|GENERAL SAFETY|NAVIGATIONAL SAFETY|SAFETY CONDITIONS', re.I)
HD = re.compile(r'\n[ \t]*(?:\*+ ?)?(?:[A-F]\. (?=[A-Z]{3})|SIGNIFICANT |MARINE CASUALT|VESSEL SAFETY COND|GENERAL SAFETY|NAVIGATIONAL SAFETY|COMMERCIAL VESSEL SAFETY|NSTR|PORT SAFETY|MARITIME SAFETY)[^\n]*')
IN = re.compile(r'allision|allided|collision|collided|ground(ed|ing)|aground|sank|sunk|sinking|capsiz|flood(ed|ing)|\bfire\b|explosion|adrift|drag(ged|ging)|broke (free|loose|away)|break ?away|parted|struck|injur|overboard|death|fatal|person in the water|near miss|close quarters|took on water|taking on water|heavy (weather|seas)', re.I)
SP = re.compile(r'discharg|spill|sheen|pollution|gallons?|\bgal\b', re.I)
PA = re.compile(r'letter of deviation|\bLOD\b|notice of arrival|\bNOA\b|letter of warning|detention|detained|operational control|document|license|security (breach|violation)|TWIC|inspection', re.I)
def when(g, y, m):
    dd, mo, yy = g; mo = MN[mo[:3].upper()]
    if yy: Y = int(yy) if len(yy) == 4 else 2000 + int(yy) if int(yy) < 60 else 1900 + int(yy)
    else: Y = y - 1 if mo > m else y
    try: t = d.date(Y, mo, int(dd))
    except ValueError: return None
    lag = (y * 12 + m) - (t.year * 12 + t.month)
    if -1 <= lag <= 5: return t.isoformat()
    if yy and 11 <= lag <= 14:      # a January report that still carries last year's number
        return t.replace(year=t.year + 1).isoformat()
    return None
def main():
    O = []; seen = set()
    B0 = H + '/../bopc'; J = []
    for r in csv.DictReader(open(H + '/index.csv', encoding='utf-8-sig')):
        y, m = map(int, r['Month'].split('-')); J.append((r['Month'], y, m, f"{H}/{r['Text file']}"))
    for r in csv.DictReader(open(B0 + '/index.csv', encoding='utf-8-sig')):
        if r['Type'] != 'Coast Guard report' or not r['Text file']: continue
        f = f"{B0}/{r['Text file']}"; x = re.findall(M + r'[ .]*(20\d\d)', r['Title'] + ' ' + open(f, encoding='utf-8').read()[:900])
        if x: J.append((r['Source'], int(x[0][1]), MN[x[0][0][:3].upper()] , f))
    for k, y, m, f in J:
        P = re.split(r'\n=== PAGE \d+ ===\n', open(f, encoding='utf-8').read())
        on = False
        for n, t in enumerate(P[1:], 1):
            c = len(A.findall(t)) + len(B.findall(t))
            if not (PG.search(t) and c) and not (on and c >= 2): on = False; continue
            on = True; t = HD.sub('\n\x00', '\n' + t); L = []
            for x in A.finditer(t): L.append((x.start(), x.end(), x['t'], x.groups()[1:4]))
            for x in B.finditer(t):
                if not any(a - 3 <= x.start() <= e or abs(a - x.start()) < 4 for a, e, *_ in L): L.append((x.start(), x.end(), (x['t'] or '').strip('()'), x.groups()[:3]))
            L.sort()
            for i, (a, e, ti, g) in enumerate(L):
                z = t[e:L[i + 1][0] if i + 1 < len(L) else len(t)].split('\x00')[0]
                z = re.sub(r'\s+', ' ', re.split(r'\n\s*\n\s*\n', z)[0]).strip(' -–:'); ti = re.sub(r'^(Marine Casualty|Port Safety)\s*[-–]\s*', '', re.sub(r'\s+', ' ', ti).strip(' -–*,&'))
                w = when(g, y, m)
                if not w or len(z) < 25 or len(re.findall(r'[a-z]{3,}', z)) < 5: continue
                q = (w, re.sub(r'\W', '', z.lower())[:38])
                q2 = (w, re.sub(r'\W', '', ti.lower())[:14], len(z) // 60) if k[:4] == 'http' else None
                if q in seen or q2 and any((q2[0], q2[1], q2[2] + j) in seen for j in (-1, 0, 1)): continue
                seen.add(q); seen.add((w, re.sub(r'\W', '', ti.lower())[:14], len(z) // 60)); s = ti + ' ' + z
                gp = 'p' if re.search(r'letter of deviation|\bLOD\b', ti, re.I) else 'i' if IN.search(ti + ' ' + z[:400]) and not re.search(r'notice of arrival|fire ?fighting|fire (drill|pump|main|detect|damper|extingu)|gangway', s, re.I) else 's' if SP.search(s) else 'e' if re.search(r'(loss|reduc|limited|equipment|steering|propulsion|power|engine|fail)', ti, re.I) and not PA.search(ti) else 'p'
                z = re.split(r' \*+ ?[A-F]\. [A-Z]{4}', z)[0]
                if ti.upper() == 'LOW': ti = 'Letter of Warning'
                if len(z) > 1400: z = z[:1400].rsplit(' ', 1)[0] + ' …'
                O.append([w, ti[:95], z, k, n, gp])
    O.sort(); p = H + '/cases.json'
    if os.path.exists(p) and len(O) < .8 * len(json.load(open(p))): raise SystemExit('Far fewer cases than before. Nothing changed.')
    json.dump(O, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':')); print(len(O), 'cases')
if __name__ == '__main__': main()
