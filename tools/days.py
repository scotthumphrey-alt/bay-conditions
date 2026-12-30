"""One line per day since 2010: the most unusual wind, waves, high water, low water and current anywhere the app covers.

Writes data/days.json for the date lookup. Past days stay as they are; a normal run redoes only the last 100 days.
'Unusual' compares a reading with every day at the same station (percent of days that were lower)."""
import datetime as d, json, os, sys
from compare import app, at, base, pct, predicted, surges, LA, T0, DATA, MON
W = ['sf', 'p1', 'al', 'om', 'ri', 'pp', 'dp', 'am', 'up', 'pc', 'pi']; T = ['sf', 'al', 'ri', 'am', 'pc']; C = 'gg bb a9 oh pr ss dp cb am pc pi'.split()
P = DATA + 'days.json'
def main(full):
    n = len(app('wind_sf')['v']); old = {} if full or not os.path.exists(P) else {r[0]: r for r in json.load(open(P))['d']}
    I = {}
    for i in range(n): I.setdefault(at(i).astimezone(LA).date(), []).append(i)
    D = sorted(I); cut = D[-1] - d.timedelta(days=100); todo = [x for x in D if x.isoformat() not in old or x > cut]
    SG = surges(); PT = {}; a = todo[0]
    while a <= todo[-1]:
        b = min(a + d.timedelta(days=180), todo[-1] + d.timedelta(days=2)); PT.update(predicted(a - d.timedelta(days=1), b)); a = b + d.timedelta(days=1) if b < todo[-1] else todo[-1] + d.timedelta(days=1)
    def best(ks, pre, x, fn, low=False):
        o = []
        for k in ks:
            v = app(pre + k)['v']; r = [(v[i], i) for i in I[x] if i < len(v) and v[i] is not None]
            if len(r) < 3: continue
            m = (min if low else max)(r, key=lambda q: q[0]); L = base(pre + k, fn); p = pct(L, m[0]); o.append((round(100 - p, 1) if low else p, k, m[0], m[1]))
        return max(o, key=lambda q: (q[0], abs(q[2]))) if o else None
    h = lambda i: at(i).astimezone(LA).hour
    for x in todo:
        w = best(W, 'wind_', x, max); s = best(['sb'], 'wave_', x, max); hi = best(T, 'tide_', x, max); lo = best(T, 'tide_', x, min, True)
        e = best(C, 'cur_', x, min, True); f = best(C, 'cur_', x, max); c = max([q for q in (e, f) if q], key=lambda q: q[0], default=None)
        v = app('tide_sf')['v']; g = max(((v[i] - PT[at(i)], i) for i in I[x] if i < len(v) and v[i] is not None and PT.get(at(i)) is not None), default=None)
        if w:
            o = app('wind_' + w[1]); G = [o['g'][i] for i in I[x] if i < len(o['g']) and o['g'][i] is not None]; w = [w[1], round(w[2]), round(max(G)) if G else None, o['d'][w[3]], h(w[3]), w[0]]
        z = lambda q: q and [q[1], round(q[2], 1), h(q[3]), q[0]]
        old[x.isoformat()] = [x.isoformat(), w, z(s), z(hi), z(lo), g and [round(g[0], 1), h(g[1]), pct(SG, g[0])], z(c)]
    R = [old[k] for k in sorted(old)]
    if len(R) < len(D) - 2: raise SystemExit('Days are missing. Nothing changed.')
    json.dump({'d': R}, open(P + '.tmp', 'w'), separators=(',', ':')); os.replace(P + '.tmp', P); print(len(R), 'days,', len(todo), 'worked out')
if __name__ == '__main__': main('--full' in sys.argv)
