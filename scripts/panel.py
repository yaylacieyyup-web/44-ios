#!/usr/bin/env python3
"""44 panosu: App Store Analytics raporlarını (indirme, sayfa görüntülenme, oturum) günlük özetler.
İlk çalışmada Apple'dan sürekli rapor ister; Apple ilk verileri 1-2 gün içinde hazırlar.
Çıktı: panel.json (gün gün sayılar). Kimlik ya da kişisel veri içermez."""
import csv, gzip, io, json, os, sys, time
from collections import defaultdict
import jwt, requests

API = 'https://api.appstoreconnect.apple.com'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUNDLE = json.load(open(os.path.join(ROOT, 'ios-config.json')))['bundleId']
OUT = sys.argv[1] if len(sys.argv) > 1 else 'panel.json'


def tok():
    k = open(os.environ['KEY_PATH']).read(); n = int(time.time())
    return jwt.encode({'iss': os.environ['ISSUER_ID'].strip(), 'iat': n, 'exp': n + 900, 'aud': 'appstoreconnect-v1'}, k,
                      algorithm='ES256', headers={'kid': os.environ['KEY_ID'].strip()})


def api(m, p, body=None):
    r = requests.request(m, p if p.startswith('http') else API + p, json=body, headers={'Authorization': 'Bearer ' + tok()})
    if r.status_code >= 300:
        print('!!', m, p, r.status_code, r.text[:600]); return None
    return r.json() if r.text else {}


def all_pages(p):
    out = []
    while p:
        j = api('GET', p)
        if not j: break
        out += j.get('data', []); p = j.get('links', {}).get('next')
    return out


old = {}
try:
    old = json.load(open(OUT))
except Exception:
    pass
res = {'guncel': time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime()), 'durum': '', 'gun': old.get('gun', {}), 'ulke': old.get('ulke', {}), 'kaynak': old.get('kaynak', {}), 'src': old.get('src', {}), 'seg': old.get('seg', [])}

aid = api('GET', '/v1/apps?filter[bundleId]=' + BUNDLE)['data'][0]['id']
reqs = all_pages(f'/v1/apps/{aid}/analyticsReportRequests')
ongoing = [r for r in reqs if r['attributes'].get('accessType') == 'ONGOING' and not r['attributes'].get('stoppedDueToInactivity')]
if not ongoing:
    r = api('POST', '/v1/analyticsReportRequests', {'data': {'type': 'analyticsReportRequests', 'attributes': {'accessType': 'ONGOING'},
                                                          'relationships': {'app': {'data': {'type': 'apps', 'id': aid}}}}})
    print('Apple\'dan sürekli rapor istendi', r and r['data']['id'])
    res['durum'] = 'Apple raporları hazırlıyor (ilk veriler 1-2 gün içinde gelir).'
    json.dump(res, open(OUT, 'w'), ensure_ascii=False, indent=1); sys.exit(0)
rids = [ongoing[0]['id']]
snap = [r for r in reqs if r['attributes'].get('accessType') == 'ONE_TIME_SNAPSHOT']
if not snap:
    r = api('POST', '/v1/analyticsReportRequests', {'data': {'type': 'analyticsReportRequests', 'attributes': {'accessType': 'ONE_TIME_SNAPSHOT'},
                                                          'relationships': {'app': {'data': {'type': 'apps', 'id': aid}}}}})
    print('Geçmiş veriler için tek seferlik rapor istendi', r and r['data']['id'])
else:
    rids.append(snap[0]['id'])

WANT = {'App Downloads Standard': 'indir', 'App Store Discovery and Engagement Standard': 'kesif', 'App Sessions Standard': 'oturum'}
# her rapor isteği (sürekli + geçmiş) ayrı tutulur; aynı gün iki kaynakta varsa büyük olanı alınır (çift sayım olmaz)
src = old.get('src', {})
seen = set(old.get('seg', []))
newseen = set(seen)
found = 0
for rid in rids:
    S = src.setdefault(rid, {'gun': {}, 'ulke': {}, 'kaynak': {}})
    for rep in all_pages(f'/v1/analyticsReportRequests/{rid}/reports'):
        name = rep['attributes'].get('name')
        if name not in WANT: continue
        kind = WANT[name]
        for inst in all_pages(f'/v1/analyticsReports/{rep["id"]}/instances?filter[granularity]=DAILY'):
            for seg in all_pages(f'/v1/analyticsReportInstances/{inst["id"]}/segments'):
                if seg['id'] in seen: continue
                url = seg['attributes'].get('url')
                if not url: continue
                raw = requests.get(url).content
                try: raw = gzip.decompress(raw)
                except Exception: pass
                for row in csv.DictReader(io.StringIO(raw.decode('utf-8', 'replace')), delimiter='\t'):
                    d = (row.get('Date') or '').replace('-', '')
                    if not d: continue
                    found += 1
                    g = S['gun'].setdefault(d, {})
                    add = lambda k, n: g.__setitem__(k, g.get(k, 0) + n)
                    c = int(float(row.get('Counts') or 0))
                    if kind == 'indir':
                        t = (row.get('Download Type') or '').lower()
                        key = 'ilk' if 'first' in t else 'yeniden' if 'redownload' in t else 'diger'
                        add(key, c)
                        if key == 'ilk':
                            u = row.get('Territory') or '?'; S['ulke'][u] = S['ulke'].get(u, 0) + c
                            k = row.get('Source Type') or '?'; S['kaynak'][k] = S['kaynak'].get(k, 0) + c
                    elif kind == 'kesif':
                        ev = (row.get('Event') or '').lower()
                        if 'page view' in ev: add('sayfa', c)
                        elif 'impression' in ev: add('gosterim', c)
                    elif kind == 'oturum':
                        add('oturum', int(float(row.get('Sessions') or 0)))
                newseen.add(seg['id'])
gun = defaultdict(dict)
for S in src.values():
    for d, v in S['gun'].items():
        for k, n in v.items(): gun[d][k] = max(gun[d].get(k, 0), n)
top = lambda key: max((S[key] for S in src.values()), key=lambda m: sum(m.values()), default={})
res['gun'] = dict(sorted(gun.items())[-400:])
res['ulke'] = dict(sorted(top('ulke').items(), key=lambda x: -x[1])[:15])
res['kaynak'] = dict(sorted(top('kaynak').items(), key=lambda x: -x[1])[:8])
res['src'] = src
res['seg'] = sorted(newseen)[-5000:]
res['durum'] = '' if res['gun'] else 'Apple raporları hazırlıyor (ilk veriler 1-2 gün içinde gelir).'
print('satir', found, 'gun', len(res['gun']))
json.dump(res, open(OUT, 'w'), ensure_ascii=False, indent=1)
