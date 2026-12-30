"""Compares events from the Harbor Safety Committee minutes with sensor records.

Reads minutes/hsc/events-list.csv (one row per event) and writes minutes/hsc/events.csv.
To add an event, add a row to events-list.csv and run:  python tools/compare.py
Stops without changing anything if a quote is not on the page it names.

From 2010 on, readings come from the data folder. Before that, they come from NOAA.
"Area" picks the sensors: central bay, oakland, richmond, carquinez, delta, offshore, golden gate, fog, tsunami.
"Causes": wind, waves, current, ebb, flood, high-water, low-tide, surge, with spaces between. Leave blank for fog and tsunami.
"Date certainty": exact, range, or from sensors.
"Likely date": when the sensors show that the minutes have the wrong date, the date they point to.
"Fixed rating" and "Fixed sensor text" replace the computed ones; fog events need both.
"""
import array, base64, bisect, csv, datetime as d, gzip, json, os, re, sys, time
from zoneinfo import ZoneInfo
import requests
HERE = os.path.dirname(os.path.abspath(__file__)); DATA = HERE + '/../data/'; HSC = HERE + '/../minutes/hsc/'
LA = ZoneInfo('America/Los_Angeles'); U = d.timezone.utc; T0 = d.datetime(2010, 1, 1, 8, tzinfo=U)
RC = json.load(open(DATA + 'recent.json')); un = lambda s, c: array.array(c, base64.b64decode(s)); CA = {}
API = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter'
ID = dict(sf='9414290', p1='9414311', al='9414750', ri='9414863', pp='9414847', om='9414769', dp='9415141', am='9415102', up='9415118', pc='9415144', pi='9415115')
NM = dict(sf='San Francisco (Golden Gate)', p1='San Francisco Pier 1', al='Alameda', ri='Richmond', pp='Point Potrero, Richmond', om='Oakland Middle Harbor', dp='Davis Point', am='Martinez', up='Railroad bridge, Benicia', pc='Port Chicago', pi='Pittsburg', sb='the offshore buoy 46026')
AREA = {'central bay': ('sf al p1 om ri', 'a9'), 'oakland': ('al om p1 sf', 'oh'), 'richmond': ('ri pp sf', 'pr'), 'carquinez': ('up am dp pc', 'am'), 'delta': ('pi pc', None), 'offshore': ('sb sf', 'gg'), 'golden gate': ('sf p1', 'gg'), 'fog': ('sf', None), 'tsunami': ('sf', None)}
CUR = dict(gg=('SFB1203', 18), a9=('PCT0431', 1), oh=('s10010', 2), am=('s06010', 16), pr=('PCT0656', 1))
CN = dict(a9='Anchorage 9', oh='Oakland Harbor', pr='Point Richmond area', am='Martinez', gg='Golden Gate')
MON = 'January February March April May June July August September October November December'.split()

def app(k):
    if k in CA: return CA[k]
    j = json.load(open(DATA + k + '.json')); q = RC['s'].get(k); m = 10 if k[:4] in ('wind', 'wave') else 100; o = {}
    for f in 'vgd':
        if not isinstance(j.get(f), str): continue
        c = 'B' if f == 'd' else 'h'; a = list(un(j[f], c))
        if q and f in q: a = a[:RC['from']] + list(un(q[f], c))
        o[f] = [None if x == (255 if f == 'd' else -32768) else x * 2 if f == 'd' else x / m for x in a]
    CA[k] = o; return o
hr = lambda t: int((t - T0).total_seconds() // 3600)
at = lambda i: T0 + d.timedelta(hours=i)
def day(s, after=0): return (d.datetime.strptime(s, '%Y-%m-%d') + d.timedelta(days=after)).replace(tzinfo=LA).astimezone(U)
P = lambda s: d.datetime.strptime(s[:16], '%Y-%m-%d %H:%M').replace(tzinfo=U)
num = lambda x: float(x) if x not in ('', None) else None
def api(**q):
    e = None
    for i in range(5):
        try:
            j = requests.get(API, params=dict(q, units='english', time_zone='gmt', format='json'), timeout=60).json(); m = j.get('error', {}).get('message', '')
            if not m or 'No data' in m or 'No Predictions' in m: return j
            e = m
        except (requests.RequestException, ValueError) as x: e = x
        time.sleep(3 * (i + 1))
    raise SystemExit(f'STOPPED, nothing changed: NOAA did not answer for {q}: {e}')
ymd = lambda a, b: dict(begin_date=a.strftime('%Y%m%d'), end_date=b.strftime('%Y%m%d'))
def series(k, a, b, f='v'):
    v = app(k)[f]; return [(at(i), v[i]) for i in range(max(0, hr(a)), min(hr(b), len(v))) if v[i] is not None]
def buoy(a, b, C={}):
    o = []
    for y in range(a.year, b.year + 1):
        if y not in C:
            r = requests.get(f'https://www.ndbc.noaa.gov/data/historical/stdmet/46026h{y}.txt.gz', timeout=90); C[y] = gzip.decompress(r.content).decode() if r.ok else ''
        hd = []
        for l in C[y].splitlines():
            c = l.split()
            if not c or not c[0].isdigit(): hd = c; continue
            k = 5 if len(hd) > 4 and hd[4] in ('mm', 'mn') else 4; yy = int(c[0]); yy += 1900 if yy < 100 else 0
            t = d.datetime(yy, int(c[1]), int(c[2]), int(c[3]), int(c[4]) if k == 5 else 0, tzinfo=U)
            if not a <= t < b: continue
            z = lambda i, m: None if float(c[i]) >= m else float(c[i])
            w, g, h = z(k + 1, 99), z(k + 2, 99), z(k + 3, 99); o.append((t, w and w * 1.94384, g and g * 1.94384, z(k, 999), h and h * 3.28084))
    return o
def wind(x, a, b):
    """(time, wind, gust, direction). Before 2010, a reading counts only if its neighbors support it."""
    if a >= T0:
        o = app('wind_' + x); return [(at(i), o['v'][i], o['g'][i], o['d'][i]) for i in range(hr(a), min(hr(b), len(o['v']))) if o['v'][i] is not None]
    if x == 'sb': return [r[:4] for r in buoy(a, b) if r[1] is not None]
    L = []; s = a
    while s < b:
        e = min(b, s + d.timedelta(days=28))
        for r in api(product='wind', station=ID[x], **ymd(s, e)).get('data', []):
            t = P(r['t']); v = num(r['s'])
            if v is not None and a <= t < b: L.append((t, v, num(r['g']), num(r['d'])))
        s = e + d.timedelta(days=1)
    L = sorted(set(L), key=lambda r: r[0]); K = []
    G = sorted((L[i + 1][0] - L[i][0]).total_seconds() for i in range(len(L) - 1)); hourly = bool(G) and G[len(G) // 2] > 2000
    n, far, need, up = (2, 7300, 1, 14) if hourly else (3, 1800, 2, 8)
    for i, r in enumerate(L):
        nb = [q[1] for q in L[max(0, i - n):i] + L[i + 1:i + n + 1] if abs((q[0] - r[0]).total_seconds()) <= far]
        if len(nb) < need or r[1] > max(nb) + up or r[1] > 60: continue
        cap = r[1] * 2.2 + 14 if hourly else max(r[1] * 1.9, r[1] + 14); K.append((r[0], r[1], r[2] if r[2] and r[2] <= cap else None, r[3]))
    return K
BL = {}
def base(k, fn):
    """The most extreme reading of each day since 2010, sorted. This is what 'top 5% of days' compares with."""
    if (k, fn) not in BL:
        D = {}
        for i, v in enumerate(app(k)['v'][:148821]):      # fixed history, so ratings do not drift from week to week
            if v is not None: D.setdefault(i // 24, []).append(v)
        BL[k, fn] = sorted(fn(v) for v in D.values() if len(v) >= 18)
    return BL[k, fn]
pct = lambda L, v: round(100 * bisect.bisect_left(L, v) / len(L), 1)
SG = []
def predicted(a, b): return {P(r['t']): num(r['v']) for r in api(product='predictions', station='9414290', datum='MLLW', interval='h', **ymd(a, b)).get('predictions', [])}
def surges():
    if not SG:
        T = {}
        for y in range(2010, 2027):
            for x in ((1, 1, 6, 30), (7, 1, 12, 31)): T.update(predicted(d.date(y, *x[:2]), d.date(y, *x[2:])))
        D = {}
        for i, v in enumerate(app('tide_sf')['v'][:148821]):
            if v is not None and at(i) in T: D.setdefault(i // 24, []).append(v - T[at(i)])
        SG.extend(sorted(max(v) for v in D.values() if len(v) >= 18))
    return SG
def tide(st, k, a, b):
    if a >= T0: return series(k, a, b)
    return [(P(r['t']), num(r['v'])) for r in api(product='hourly_height', station=st, datum='MLLW', **ymd(a, b)).get('data', []) if num(r['v']) is not None and a <= P(r['t']) < b]

def fmt(t): t = t.astimezone(LA); return f"{MON[t.month - 1][:3]} {t.day}, {t.year} {t.hour % 12 or 12}:{t.minute:02d} {'PM' if t.hour > 11 else 'AM'}"
def frm(x): return '' if x is None else ' from ' + ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'][int((x + 22.5) // 45) % 8]
def rare(p): return next((f'top {100 - q}% of days' for q in (99, 95, 90, 75) if p >= q), 'ordinary')
def check(e):
    a, b = day(e['Date']), day(e['End date'] or e['Date'], 1); st, cu = AREA[e['Area']]; S = []; X = []
    for c in e['Causes'].split():
        if c == 'wind':
            W = []
            for k in st.split():
                r = wind(k, a, b)
                if len(r) >= 3: m = max(r, key=lambda q: q[1]); W.append((pct(base('wind_' + k, max), m[1]), k, m, max((q[2] for q in r if q[2]), default=None)))
            far = ''
            if not W and e['Area'] in ('central bay', 'oakland', 'richmond', 'golden gate'):
                r = wind('pc', a, b); far = ' (far from the scene)'
                if len(r) >= 3: m = max(r, key=lambda q: q[1]); W.append((pct(base('wind_pc', max), m[1]), 'pc', m, max((q[2] for q in r if q[2]), default=None)))
            if not W: X.append('No wind readings.'); continue
            p, k, m, g = max(W, key=lambda w: (w[0], w[1])); S.append(p); X.append(f"Wind {round(m[1])} knots{frm(m[3])}" + (f', gusts {round(g)}' if g else '') + f' at {NM[k]}{far}, {fmt(m[0])}: {rare(p)}.')
        elif c in ('current', 'ebb', 'flood'):
            if not cu: X.append('No current prediction near this spot.'); continue
            if a >= T0: v = [x for _, x in series('cur_' + cu, a, b)]
            else: v = [float(z['Velocity_Major']) for z in api(product='currents_predictions', station=CUR[cu][0], bin=CUR[cu][1], **ymd(a, b)).get('current_predictions', {}).get('cp', []) if a <= P(z['Time']) < b]
            if not v: X.append('No current prediction for that day.'); continue
            o = []
            if c != 'flood': o.append((round(100 - pct(base('cur_' + cu, min), min(v)), 1), f'ebb {round(-min(v), 1)} knots'))
            if c != 'ebb': o.append((pct(base('cur_' + cu, max), max(v)), f'flood {round(max(v), 1)} knots'))
            q = max(o); S.append(q[0]); X.append(f'Strongest predicted {q[1]} at {CN[cu]}: {rare(q[0])}.')
        elif c == 'waves':
            w = series('wave_sb', a, b) if a >= T0 else [(r[0], r[4]) for r in buoy(a, b) if r[4]]
            if not w: X.append('No wave readings.'); continue
            m = max(w, key=lambda r: r[1]); p = pct(base('wave_sb', max), m[1]); S.append(p); X.append(f"Waves {round(m[1], 1):g} ft at the {'San Francisco Bar buoy' if a >= T0 else 'offshore buoy 46026'}, {fmt(m[0])}: {rare(p)}.")
        elif c in ('high-water', 'surge', 'low-tide'):
            if c == 'high-water' and e['Area'] == 'delta':
                o = tide('9415144', 'tide_pc', a, b)
                if o: m = max(o, key=lambda r: r[1]); p = pct(base('tide_pc', max), m[1]); S.append(p); X.append(f'Water reached {round(m[1], 1):g} ft above MLLW at Port Chicago, {fmt(m[0])}: {rare(p)}.'); continue
            o = tide('9414290', 'tide_sf', a, b)
            if not o: X.append('No tide readings.'); continue
            if c == 'low-tide':
                m = min(o, key=lambda r: r[1])
                if e['Area'] == 'delta': X.append(f'No tide sensor nearby. Low tide {round(m[1], 1):g} ft at the Golden Gate.'); continue
                p = round(100 - pct(base('tide_sf', min), m[1]), 1); S.append(p); X.append(f'Low tide {round(m[1], 1):g} ft (MLLW) at the Golden Gate, {fmt(m[0])}: {rare(p)}.'); continue
            T = predicted(a, b); g = max((v - T[t], t) for t, v in o if t in T); gp = pct(surges(), g[0])
            if c == 'surge': S.append(gp); X.append(f'Water ran {round(g[0], 1):g} ft above prediction at the Golden Gate, {fmt(g[1])}: {rare(gp)}.'); continue
            m = max(o, key=lambda r: r[1]); p = pct(base('tide_sf', max), m[1]); S.append(max(p, gp)); X.append(f'High tide {round(m[1], 1):g} ft (MLLW) at the Golden Gate, {fmt(m[0])}: {rare(p)}. Up to {round(g[0], 1):g} ft above prediction.')
        else: raise SystemExit(f'STOPPED, nothing changed: unknown cause "{c}" on {e["Date"]}')
    x = ' '.join(X)
    if not S: return 'No sensor', x
    if e['Cause given'] == 'no': return ('Cause not given; conditions rough' if max(S) >= 90 else 'Cause not given; nothing unusual'), x
    v = 'No' if max(S) < 75 else 'Partly' if min(S) < 75 else 'Yes, strongly' if max(S) >= 95 else 'Yes'
    if v[0] == 'Y' and e['Date certainty'] != 'exact': v = 'Likely' if max(S) >= 99 else 'Possible'
    return v, x
def tsunami(e):
    n = (day(e['Date']) - T0).total_seconds() / 360      # the file counts in tenths of an hour
    for x in json.load(open(DATA + 'tsunami.json'))['e']:
        if n <= x['a'] < n + 480 and x.get('ht'): return 'Yes', f"Tsunami recorded at the Golden Gate, about {x['ht'] * 3.28084:.1f} ft above the normal tide."
    return 'No sensor', 'This tsunami is not in the app yet.'

plain = lambda s: re.sub(r'\W+', '', s).lower()
def main():
    idx = {r['Month']: r for r in csv.DictReader(open(HSC + 'index.csv', encoding='utf-8-sig'))}
    L = sorted(csv.DictReader(open(HSC + 'events-list.csv', encoding='utf-8-sig')), key=lambda r: r['Date']); O = []; bad = []
    for e in L:
        r = idx.get(e['Minutes month']); p = re.split(r'=== PAGE \d+ ===', open(HSC + r['Text file'], encoding='utf-8').read()) if r else []
        n = int(e['PDF page'])
        if e['Area'] not in AREA: bad.append(f"{e['Date']}: unknown area {e['Area']}")
        if n >= len(p) or not plain(e['Quote']) or plain(e['Quote']) not in plain(p[n]): bad.append(f"{e['Date']}: quote is not on page {n} of {e['Minutes month']}")
    if bad: raise SystemExit('STOPPED, nothing changed:\n' + '\n'.join(bad))
    for e in L:
        v, x = ('', '') if e['Area'] == 'fog' or e['Fixed sensor text'] else tsunami(e) if e['Area'] == 'tsunami' else check(e)
        r = idx[e['Minutes month']]; sure = {'exact': 'Within a day or so' if e['End date'] else 'Exact', 'range': 'Range only', 'from sensors': 'From records'}[e['Date certainty']]
        O.append([e['Date'], e['End date'], e['Place'], e['Kind'], e['What happened'], e['Fixed rating'] or v or 'No sensor', e['Fixed sensor text'] or x, e['Note'], e['Quote'], e['Minutes month'], e['PDF page'], sure, r['Text file'], r['Source'], e.get('Likely date') or ''])
    with open(HSC + 'events.csv.tmp', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(['Date', 'End date', 'Place', 'Kind', 'What happened', 'Sensors agree', 'What the sensors showed', 'Note', 'Quote', 'Minutes month', 'PDF page', 'Date certainty', 'Text file', 'Source', 'Likely date']); w.writerows(O)
    os.replace(HSC + 'events.csv.tmp', HSC + 'events.csv'); print(len(O), 'events compared')
if __name__ == '__main__': main()
