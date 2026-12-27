"""Saves surface currents from high-frequency radar for San Francisco Bay, 500 m grid.

NOAA keeps only about the last 91 days, so this writes each new stretch to its own file and never rewrites old ones.
Each file: t = hours since 1970 UTC, lat, lon, u = east, v = north, in cm/s; -32767 means no reading.
"""
import requests, numpy as np, glob, os, time, sys
URL = 'https://dods.ndbc.noaa.gov/thredds/dodsC/hfradar_uswc_500m.dods'; OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'radar')
def ask(q, t):
    for i in range(6):
        try:
            r = requests.get(URL + '?' + q, timeout=120); r.raise_for_status(); b = r.content
            return np.frombuffer(b[b.index(b'\nData:\n') + 7:][8:], t)
        except Exception as e: err = e; time.sleep(10 * (i + 1))
    print('Radar download failed:', err); sys.exit(1)
la, lo, T = ask('lat', '>f4'), ask('lon', '>f4'), ask('time', '>i4') // 3600
if len(la) != 153 or len(lo) != 106: print('The radar grid changed shape', len(la), len(lo)); sys.exit(1)
F = sorted(glob.glob(OUT + '/*.npz')); last = int(np.load(F[-1])['t'].max()) if F else 0
ix = np.flatnonzero((T > last) & (T < time.time() / 3600 - 36))   # leave the newest hours until the stations have all reported
if not len(ix): print('No new radar hours'); sys.exit(0)
if F and T[ix[0]] > last + 24: print('Warning: the radar record has a gap of', T[ix[0]] - last, 'hours')
o = {}
for k in 'uv':
    A = [ask(f'{k}.{k}[{a}:{min(a + 23, ix[-1])}][0:152][0:105]', '>i4').reshape(-1, 153, 106).astype('i2') for a in range(ix[0], ix[-1] + 1, 24)]
    o[k] = np.concatenate(A)
os.makedirs(OUT, exist_ok=True); d = lambda h: time.strftime('%Y-%m-%d', time.gmtime(int(h) * 3600))
name = f'{OUT}/{d(T[ix[0]])}_to_{d(T[ix[-1]])}.npz'; np.savez_compressed(name, t=T[ix].astype('i4'), lat=la, lon=lo, **o)
print('Saved', len(ix), 'radar hours in', os.path.basename(name), os.path.getsize(name) // 1024, 'KB; readings', f"{(o['u'] != -32767).mean():.1%}")
