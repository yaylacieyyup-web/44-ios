#!/usr/bin/env python3
"""iOS projesini ayarlar: Info.plist (ad, AdMob, izleme izni), Apple ile giriş izni, yalnızca iPhone + dikey ekran, ikon ve açılış ekranı.
`npx cap sync ios` sonrasında (yerelde ve GitHub Actions'ta) çalıştırılır. Tekrar çalıştırmak güvenlidir."""
import json, os, plistlib, re, shutil
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
cfg = json.load(open(os.path.join(R, 'ios-config.json')))
app = os.path.join(R, 'ios', 'App', 'App')

assert re.fullmatch(r'ca-app-pub-\d{16}~\d{10}', cfg['admobAppId']), 'admobAppId biçimi yanlış (ca-app-pub-…~…)'
assert re.fullmatch(r'ca-app-pub-\d{16}/\d{10}', cfg['rewardedId']), 'rewardedId biçimi yanlış (ca-app-pub-…/…)'

p = os.path.join(app, 'Info.plist')
d = plistlib.load(open(p, 'rb'))
d['CFBundleDisplayName'] = cfg.get('displayName', '44')
d['CFBundleDevelopmentRegion'] = 'tr'
d['CFBundleLocalizations'] = ['tr', 'en']
d['ITSAppUsesNonExemptEncryption'] = False
d['UIRequiredDeviceCapabilities'] = ['arm64']
d['UIStatusBarHidden'] = True
d['UIViewControllerBasedStatusBarAppearance'] = False
d['UIRequiresFullScreen'] = True
d['LSApplicationCategoryType'] = 'public.app-category.casual-games'
d['UISupportedInterfaceOrientations'] = ['UIInterfaceOrientationPortrait']
d.pop('UISupportedInterfaceOrientations~ipad', None)
d['GADApplicationIdentifier'] = cfg['admobAppId']
d['NSUserTrackingUsageDescription'] = ('Bu izin, sana daha ilgili reklamlar göstermek için kullanılır. '
                                       'İzin vermesen de oyunu ve ödüllü reklamları kullanabilirsin.')
# Google'ın SKAdNetwork kimliği (reklam ölçümü)
d['SKAdNetworkItems'] = [{'SKAdNetworkIdentifier': 'cstr6suwn9.skadnetwork'}]
plistlib.dump(d, open(p, 'wb'))

plistlib.dump({'com.apple.developer.applesignin': ['Default'], 'com.apple.developer.game-center': True}, open(os.path.join(app, 'App.entitlements'), 'wb'))

pb = os.path.join(R, 'ios', 'App', 'App.xcodeproj', 'project.pbxproj')
s = open(pb).read()
if 'CODE_SIGN_ENTITLEMENTS' not in s:
    s, n = re.subn(r'(\n(\s*)CODE_SIGN_STYLE = Automatic;)', r'\n\2CODE_SIGN_ENTITLEMENTS = App/App.entitlements;\1', s)
    assert n == 2, n
s = re.sub(r'PRODUCT_BUNDLE_IDENTIFIER = [^;]+;', 'PRODUCT_BUNDLE_IDENTIFIER = %s;' % cfg['bundleId'], s)
s = re.sub(r'MARKETING_VERSION = [^;]+;', 'MARKETING_VERSION = %s;' % cfg.get('version', '1.0'), s)
s = re.sub(r'IPHONEOS_DEPLOYMENT_TARGET = [^;]+;', 'IPHONEOS_DEPLOYMENT_TARGET = 15.0;', s)
s = re.sub(r'TARGETED_DEVICE_FAMILY = [^;]+;', 'TARGETED_DEVICE_FAMILY = 1;', s)
open(pb, 'w').write(s)

ic = os.path.join(app, 'Assets.xcassets', 'AppIcon.appiconset')
shutil.copy(os.path.join(R, 'res', 'icon-1024.png'), os.path.join(ic, 'AppIcon-512@2x.png'))
sp = os.path.join(app, 'Assets.xcassets', 'Splash.imageset')
for f in os.listdir(sp):
    if f.endswith('.png'):
        shutil.copy(os.path.join(R, 'res', 'splash-2732.png'), os.path.join(sp, f))
# Yeni sürüm penceresi: sürüm ve App Store kimliğiyle doldurulup her sayfanın sonuna eklenir
pub = os.path.join(app, 'public')
assert re.fullmatch(r'\d+(\.\d+)*', cfg['version']) and re.fullmatch(r'\d+', cfg['appStoreId']) and re.fullmatch(r'#[0-9a-f]{6}', cfg['guncelleRenk'])
if os.path.isdir(pub):
    g = open(os.path.join(R, 'src', 'guncelle.js'), encoding='utf-8').read()
    for a, b in (("'__SURUM__'", cfg['version']), ("'__APPID__'", cfg['appStoreId']), ("'__RENK__'", cfg['guncelleRenk'])):
        assert g.count(a) == 1, a
        g = g.replace(a, "'%s'" % b)
    open(os.path.join(pub, 'guncelle.js'), 'w', encoding='utf-8').write(g)
    for f in os.listdir(pub):
        if f.endswith('.html'):
            h = open(os.path.join(pub, f), encoding='utf-8').read()
            if 'src="guncelle.js"' not in h:
                i = h.rfind('</body>'); assert i > 0, f
                h = h[:i] + '<script src="guncelle.js"></script>\n' + h[i:]
                open(os.path.join(pub, f), 'w', encoding='utf-8').write(h)
    print('Yeni sürüm penceresi eklendi ·', cfg['version'])
print('iOS ayarları uygulandı ·', cfg['bundleId'], '· reklam:', 'TEST' if cfg.get('adTest') else 'GERÇEK')
