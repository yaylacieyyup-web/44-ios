#!/usr/bin/env python3
"""Oyunu kaynak klasörden www/'ye kopyalar ve uygulamaya uyarlar.
Kullanım: python3 scripts/build_www.py [kaynak_oyun_klasörü]   (varsayılan ../tek-dokunus-3d)
- three.js ve yazı tipleri uygulamaya gömülür (internetsiz açılır)
- web'e özel parçalar (manifest, service worker) çıkarılır
- src/native.js, ios-config.json'daki reklam kimlikleriyle www/native.js olarak derlenir"""
import json, os, re, shutil, subprocess, sys, urllib.request
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(R, '..', 'tek-dokunus-3d'))
W = os.path.join(R, 'www')
cfg = json.load(open(os.path.join(R, 'ios-config.json')))
shutil.rmtree(W, ignore_errors=True); os.makedirs(W)
for d in ('gorsel', 'muzik', 'ses', 'radyo'):
    shutil.copytree(os.path.join(SRC, d), os.path.join(W, d))
s = open(os.path.join(SRC, 'index.html'), encoding='utf-8').read()

shutil.copy(os.path.join(R, 'res', 'sessiz.mp3'), os.path.join(W, 'sessiz.mp3'))

# three.js
shutil.copy(os.path.join(R, 'node_modules', 'three', 'build', 'three.min.js'), os.path.join(W, 'three.min.js'))
s, n = re.subn(r'<script src="https://cdnjs\.cloudflare\.com/ajax/libs/three\.js/r128/three\.min\.js"></script>',
              '<script src="three.min.js"></script>', s); assert n == 1, 'three'

# yazı tipleri
m = re.search(r'<link href="(https://fonts\.googleapis\.com/css2\?[^"]+)" rel="stylesheet">', s); assert m, 'font'
UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'
css = urllib.request.urlopen(urllib.request.Request(m.group(1).replace('&amp;', '&'), headers={'User-Agent': UA})).read().decode()
os.makedirs(os.path.join(W, 'fonts'))
def grab(u):
    name = re.sub(r'[^a-zA-Z0-9._-]', '_', u.split('/s/')[-1])
    data = urllib.request.urlopen(urllib.request.Request(u.group(1) if hasattr(u, 'group') else u, headers={'User-Agent': UA})).read()
    open(os.path.join(W, 'fonts', name), 'wb').write(data)
    return 'url(' + name + ')'
css = re.sub(r'url\((https://fonts\.gstatic\.com/[^)]+)\)', lambda mm: grab(mm.group(1)), css)
open(os.path.join(W, 'fonts', 'fonts.css'), 'w').write(css)
s = s.replace(m.group(0), '<link href="fonts/fonts.css" rel="stylesheet">')
s = re.sub(r'<link rel="preconnect" href="https://fonts\.googleapis\.com">\n?', '', s)

# web'e özel parçalar
s = re.sub(r"if\('serviceWorker'in navigator[^\n]*\n", '', s)
assert 'https://cdnjs' not in s and 'fonts.googleapis' not in s

# uygulama köprüsü
s = s.replace('</head>', '<script src="native.js"></script>\n</head>', 1)
open(os.path.join(W, 'index.html'), 'w', encoding='utf-8').write(s)
subprocess.run([os.path.join(R, 'node_modules', '.bin', 'esbuild'), os.path.join(R, 'src', 'native.js'), '--bundle',
                '--minify', '--format=iife', '--target=safari15', '--outfile=' + os.path.join(W, 'native.js'),
                '--define:__REWARD_ID__=' + json.dumps(cfg['rewardedId']),
                '--define:__AD_TEST__=' + ('true' if cfg.get('adTest') else 'false')], check=True)
print('www hazır ·', 'TEST reklamları' if cfg.get('adTest') else 'GERÇEK reklamlar', '·', cfg['rewardedId'])
