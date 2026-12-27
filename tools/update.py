"""Weekly update. Adds new readings to data/recent.json, which the page joins to the fixed history files.

Refetches the last 45 days (NOAA replaces early readings with verified ones), repeats the checks for
false readings, and writes nothing at all if any download fails or the result looks wrong.
"""
import requests, json, math, time, sys, os, base64, array, bisect, collections, statistics as st, datetime as d
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
API = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter'
T0 = d.datetime(2010, 1, 1, 8)          # hour 0 of every file, UTC
BASE = 148821                           # hours in the fixed history files
DAYS = 45
RS = BASE - DAYS * 24                   # recent.json always starts at this hour
WIND = dict(sf='9414290', p1='9414311', al='9414750', ri='9414863', pp='9414847', om='9414769', dp='9415141', am='9415102', up='9415118', pc='9415144', pi='9415115')
TIDE = dict(sf='9414290', al='9414750', ri='9414863', am='9415102', pc='9415144')
CUR = dict(sb=('SFB1221', 7), gg=('SFB1203', 18), bb=('SFB1207', 18), ss=('s08010', 2), oh=('s10010', 2), dp=('SFB1316', 9), cb=('SFB1318', 9), am=('s06010', 16), pc=('SFB1323', 8), pi=('SFB1326', 9))
SUB = dict(pr=('PCT0656', 1), a9=('PCT0431', 1))
hr = lambda t: (t - T0).total_seconds() / 3600
tm = lambda n: T0 + d.timedelta(hours=n)
P = lambda s: d.datetime.strptime(s[:16], '%Y-%m-%d %H:%M')
def fl(x):
    try: return float(x)
    except (TypeError, ValueError): return None
def stop(why):
    print('STOPPED, nothing changed:', why); sys.exit(1)

def get(p, a, b):
    q = dict(p, begin_date=a.strftime('%Y%m%d'), end_date=b.strftime('%Y%m%d'), units='english', time_zone='gmt', format='json', application='Bay_conditions_finder')
    for i in range(7):
        try:
            r = requests.get(API, params=q, timeout=(10, 60)); j = r.json()
            m = j.get('error', {}).get('message', '')
            if m and 'No data' not in m: raise ValueError(m)
            return j
        except Exception as e:
            err = e; time.sleep(2 * (i + 1))
    raise RuntimeError(f'{p}: {err}')
def span(p, a, b, step=28):
    L = []
    while a <= b:
        e = min(b, a + d.timedelta(days=step)); L.append((a, e)); a = e + d.timedelta(days=1)
    return [get(p, *x) for x in L]

now = d.datetime.now(d.timezone.utc).replace(tzinfo=None)
N = int(hr(now))                        # only whole hours that have finished
path = os.path.join(ROOT, 'recent.json')
old = json.load(open(path)) if os.path.exists(path) else None
end = old['n'] if old else BASE
if N <= end: print('No new hours yet, nothing to add'); sys.exit(0)
W0 = max(RS, end - DAYS * 24)           # rewrite from here
F0 = W0 - 48; A, B = tm(F0), now        # fetch a little earlier so the checks have neighbors
n2 = N - F0
blank = lambda: [None] * n2

# ---------- stored readings
un = lambda s, c: array.array(c, base64.b64decode(s))
def stored(k):
    m = 100 if k[:4] in ('tide', 'cur_') else 10
    dec = lambda o: {f: ([None if x == -32768 else x / m for x in un(o[f], 'h')] if f != 'd' else [None if x == 255 else x * 2 for x in base64.b64decode(o[f])]) for f in ('v', 'g', 'd') if f in o}
    h = {f: v[RS:BASE] for f, v in dec(json.load(open(f'{ROOT}/{k}.json'))).items()}
    if old: return dec(old['s'][k])
    return h

# ---------- downloads
def wind(i):
    raw = []
    for j in span(dict(product='wind', station=i), A, B):
        for r in j.get('data', []):
            w, u = fl(r['s']), fl(r['g'])
            if w is not None and 0 <= w < 90: raw.append((hr(P(r['t'])), w, u if u is not None and u < 120 else None, fl(r['d'])))
    return sorted(raw)
def tide(i):
    v = blank()
    for p in ('hourly_height', 'water_level'):
        for j in span(dict(product=p, station=i, datum='MLLW'), A, B):
            for r in j.get('data', []):
                if r['t'][14:16] == '00':
                    n = round(hr(P(r['t']))) - F0
                    if 0 <= n < n2 and v[n] is None: v[n] = fl(r['v'])
    return v
def cur(i, b):
    v = blank()
    for j in span(dict(product='currents_predictions', station=i, interval='60', bin=b), A, B):
        for r in j.get('current_predictions', {}).get('cp', []):
            n = round(hr(P(r['Time']))) - F0
            if 0 <= n < n2: v[n] = fl(r['Velocity_Major'])
    return v
def sub(i, b):                          # hours between peaks and slacks, filled in by calculation
    ev = {}; v = blank(); k = 0
    for j in span(dict(product='currents_predictions', station=i, interval='MAX_SLACK', bin=b), A - d.timedelta(days=2), B + d.timedelta(days=2)):
        for r in j.get('current_predictions', {}).get('cp', []): ev[P(r['Time'])] = (float(r['Velocity_Major']), r['Type'])
    L = sorted(ev.items())
    for n in range(n2):
        t = tm(F0 + n)
        while k + 1 < len(L) and L[k + 1][0] <= t: k += 1
        if k + 1 >= len(L) or L[k][0] > t: continue
        (t0, (a, x)), (t1, (c, y)) = L[k], L[k + 1]; f = (t - t0) / (t1 - t0)
        if (t1 - t0).total_seconds() > 9 * 3600: continue
        v[n] = c * math.sin(f * math.pi / 2) if x == 'slack' and y != 'slack' else a * math.cos(f * math.pi / 2) if y == 'slack' and x != 'slack' else a + (c - a) * (1 - math.cos(f * math.pi)) / 2
    return v
def buoy(s):                            # NOAA keeps 45 days here
    for i in range(6):
        try:
            r = requests.get(f'https://www.ndbc.noaa.gov/data/realtime2/{s}.txt', timeout=60); r.raise_for_status(); break
        except Exception as e:
            err = e; time.sleep(5 * (i + 1))
    else: raise RuntimeError(f'buoy {s}: {err}')
    o = []
    for l in r.text.splitlines():
        if l[:2] == '20':
            q = l.split(); f = lambda z: fl(q[z]); o.append((hr(d.datetime(*map(int, q[:5]))), f(5), f(6), f(7), f(8), f(9), f(11)))
    return sorted(set(o), key=lambda r: r[0])

try:
    with ThreadPoolExecutor(6) as x:
        fw = {k: x.submit(wind, i) for k, i in WIND.items()}; ft = {k: x.submit(tide, i) for k, i in TIDE.items()}
        fc = {**{k: x.submit(cur, *a) for k, a in CUR.items()}, **{k: x.submit(sub, *a) for k, a in SUB.items()}}
        fb = {s: x.submit(buoy, s) for s in ('46237', '46026', '46214')}
        RAW = {k: f.result() for k, f in fw.items()}; TV = {k: f.result() for k, f in ft.items()}; CV = {k: f.result() for k, f in fc.items()}; BU = {k: f.result() for k, f in fb.items()}
except Exception as e: stop(f'a download failed. {e}')
kn = lambda x: None if x is None else x * 1.94384
RAW['sb'] = [(r[0], kn(r[2]), kn(r[3]), r[1]) for r in BU['46026'] if r[2] is not None and r[2] < 60]

# ---------- strongest reading in each hour
W = {}; X = []; K = []
for k, raw in RAW.items():
    o = dict(v=blank(), g=blank(), d=blank())
    for t, w, u, q in raw:
        n = math.floor(t + 1e-6) - F0
        if not 0 <= n < n2: continue
        if o['v'][n] is None or w > o['v'][n]: o['v'][n], o['d'][n] = w, None if q is None else int(round(q))
        if u is not None and (o['g'][n] is None or u > o['g'][n]): o['g'][n] = u
    W[k] = o

# ---------- checks: a real blow shows in the readings beside it, or at another sensor
nb = lambda v, i, w=2: [v[j] for j in range(max(0, i - w), min(n2, i + w + 1)) if j != i and v[j] is not None]
def rise(k, i):
    n = 0
    for q, o in W.items():
        if q == k: continue
        for j in (i - 1, i, i + 1):
            if 0 <= j < n2 and o['v'][j] is not None:
                a = nb(o['v'], j, 3)
                if a and (o['v'][j] >= st.median(a) + 6 or (o['g'][j] or 0) >= st.median(a) + 14): n += 1; break
    return n
fix = []
for k, o in W.items():
    v, g = o['v'], o['g']; key = [r[0] for r in RAW[k]]
    for i in range(n2):
        if v[i] is None: continue
        a, b, why = nb(v, i), nb(g, i), None
        if a and v[i] >= 15 and v[i] > max(a) + 8: why = 'wind'
        elif g[i] is not None and g[i] >= 25 and ((b and g[i] > max(b) + 15) or g[i] > 2.2 * v[i] + 14): why = 'gust'
        if not why: continue
        c = 1 if why == 'wind' else 2; x = RAW[k][bisect.bisect_left(key, F0 + i - 2):bisect.bisect_left(key, F0 + i + 3)]
        H = [z for z in x if i <= math.floor(z[0] + 1e-6) - F0 < i + 1]
        p = max(H, key=lambda z: z[c] or 0); j = x.index(p)
        adj = [z[c] or 0 for z in x[max(0, j - 1):j] + x[j + 1:j + 2]]; oth = [z[c] or 0 for z in x if z is not p]; med = st.median(oth) if oth else 0
        ot = rise(k, i)
        if max(adj, default=0) - med >= .4 * (p[c] - med) or ot >= 1:
            if why == 'wind': K.append(['wind_' + k, F0 + i, 'wind', round(p[c], 1), ot])
            continue
        fix.append((k, i, why, p, [z for z in H if z is not p], med))
for k, i, why, p, rest, med in fix:
    o = W[k]; rg = max((z[2] or 0 for z in rest), default=None)
    if why == 'wind':
        if rest: q = max(rest, key=lambda z: z[1]); o['v'][i], o['d'][i], o['g'][i] = q[1], int(q[3] or 0), rg
        else: o['v'][i] = o['g'][i] = o['d'][i] = None
    else: o['g'][i] = rg
    X.append(['wind_' + k, F0 + i, why, round(p[1 if why == 'wind' else 2], 1), round(med, 1)])
for k, o in W.items():                  # the same speed and direction for 12 hours means a stuck sensor
    v, q = o['v'], o['d']; i = 0
    while i < n2:
        j = i
        while j + 1 < n2 and v[i] is not None and v[j + 1] == v[i] and q[j + 1] == q[i]: j += 1
        if v[i] and j - i >= 11:
            X.append(['wind_' + k, F0 + i, 'stuck', j - i + 1, round(v[i], 1)])
            for z in range(i, j + 1): o['v'][z] = o['g'][z] = o['d'][z] = None
        i = j + 1
J = {k: {i: abs(v[i] - (v[i - 1] + v[i + 1]) / 2) for i in range(1, n2 - 1) if None not in (v[i - 1], v[i], v[i + 1])} for k, v in TV.items()}
bad = {(k, i) for k, e in J.items() for i, x in e.items() if x > .8}
for k, i in sorted(bad):                # a jump at two gauges at once is real water, such as a tsunami
    if any((q, z) in bad for q in TIDE if q != k for z in (i - 1, i, i + 1)): print('REAL JUMP, look for a tsunami:', k, tm(F0 + i)); continue
    v = TV[k]; X.append(['tide_' + k, F0 + i, 'tide', round(v[i], 2), round((v[i - 1] + v[i + 1]) / 2, 2)])
for r in X:
    if r[2] == 'tide': TV[r[0][5:]][r[1] - F0] = None
V = dict(v=blank(), g=blank(), d=blank()); w = [r for r in BU['46237'] if r[4] is not None]; ob = [(r[0], r[4]) for s in ('46026', '46214') for r in BU[s] if r[4] is not None]
for z, r in enumerate(w):
    near = [y[4] for y in w[max(0, z - 4):z] + w[z + 1:z + 5] if abs(y[0] - r[0]) <= 3.1]; h = r[4] * 3.28084; m = 0; sus = h > 45
    if len(near) >= 2: m = st.median(near) * 3.28084; sus = sus or h > 1.5 * m + 3 or h < .45 * m - 1
    elif h > 12:
        c = [q * 3.28084 for t, q in ob if abs(t - r[0]) < 6]
        if c: m = max(c); sus = sus or h > 1.6 * m + 4
    n = math.floor(r[0] + 1e-6)
    if sus: X.append(['wave_sb', n, 'wave', round(h, 1), round(m, 1)]); continue
    n -= F0
    if 0 <= n < n2 and (V['v'][n] is None or h > V['v'][n]): V['v'][n], V['g'][n], V['d'][n] = h, r[5], r[6] and int(r[6])

# ---------- join to what is stored, and refuse anything that looks wrong
NEW = {**{'wind_' + k: o for k, o in W.items()}, 'wave_sb': V, **{'tide_' + k: dict(v=v) for k, v in TV.items()}, **{'cur_' + k: dict(v=v) for k, v in CV.items()}}
LIM = dict(wind=(0, 90), wave=(0, 45), tide=(-5, 13), cur_=(-9, 9)); out = {}; quiet = []; diff = {}
for k, o in NEW.items():
    was = stored(k); a, z = W0 - RS, end - RS; f = W0 - F0
    if len(was['v']) != z: stop(f'{k} has {len(was["v"])} stored hours, expected {z}')
    c0 = sum(x is not None for x in was['v'][a:z]); c1 = sum(x is not None for x in o['v'][f:f + z - a])
    if c1 < .8 * c0 - 3: stop(f'{k} came back with {c1} readings where {c0} are stored')
    lo, hi = LIM[k[:4]]
    if any(x is not None and not lo <= x <= hi for x in o['v'][f:]): stop(f'{k} has a value outside {lo} to {hi}')
    if k[:4] == 'cur_' and None in o['v'][f:]: stop(f'{k} predictions have holes')
    late = sum(x is not None for x in o['v'][-168:])
    if not late: quiet.append(k)
    m = [abs(x - y) for x, y in zip(was['v'][a:z], o['v'][f:]) if x is not None and y is not None]; diff[k] = (c0, c1, round(max(m, default=0), 2), sum(x > .15 for x in m))
    new = {q: list(o[q][f:]) for q in o}
    if k in ('wind_sb', 'wave_sb'):     # the buoy's quick feed is thinner than its archive, so keep the stronger reading
        for e in range(z - a):
            p, y = was['v'][a + e], new['v'][e]
            if p is not None and (y is None or y <= p + .05):
                for q in new: new[q][e] = was[q][a + e]
    out[k] = {q: was[q][:a] + new[q] for q in o}
if len(quiet) > 6: stop(f'too many sensors are silent: {quiet}')
if '--compare' in sys.argv: [print(k, *v) for k, v in diff.items()]
b16 = lambda v, m: base64.b64encode(array.array('h', [-32768 if x is None else int(round(x * m)) for x in v]).tobytes()).decode()
enc = lambda k, o: {f: base64.b64encode(bytes(255 if x is None else int(x % 360 / 2) for x in v)).decode() if f == 'd' else b16(v, 10 if k[:2] == 'wi' or k[:2] == 'wa' else 100) for f, v in o.items()}
hold = lambda L: [r for r in L if RS <= r[1] < W0]
J = dict(**{'from': RS, 'n': N}, updated=now.strftime('%Y-%m-%dT%H:%MZ'), x=hold(old['x'] if old else []) + sorted(r for r in X if W0 <= r[1] < N), k=hold(old['k'] if old else []) + sorted(r for r in K if W0 <= r[1] < N), s={k: enc(k, o) for k, o in out.items()})
if any(len(v['v']) != len(J['s']['cur_bb']['v']) for v in J['s'].values()): stop('the readings do not line up')
tmp = path + '.tmp'; json.dump(J, open(tmp, 'w'), separators=(',', ':')); os.replace(tmp, path)
print(f'Added {N - end} hours, through {tm(N)} UTC. False readings left out in the last {DAYS} days: {len([r for r in X if r[1] >= W0])}.')
print('No readings in the last week:', ', '.join(quiet) or 'none')
if os.environ.get('GITHUB_STEP_SUMMARY'): open(os.environ['GITHUB_STEP_SUMMARY'], 'a').write(f'Data now runs through **{tm(N)} UTC**.\n\nNo readings in the last week: {", ".join(quiet) or "none"}\n')
