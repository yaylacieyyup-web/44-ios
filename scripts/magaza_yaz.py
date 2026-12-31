import glob, hashlib, json, os, requests


def run(g):
    api = g['api']; ROOT = g['ROOT']
    M = json.load(open(os.path.join(ROOT, 'magaza', 'tr.json')))
    a = g['app'](); aid = a['id']
    rel = lambda t, i: {'data': {'type': t, 'id': i}}
    # 1) içerik hakları: üçüncü taraf içerik yok
    api('PATCH', f'/v1/apps/{aid}', {'data': {'type': 'apps', 'id': aid, 'attributes': {'contentRightsDeclaration': 'DOES_NOT_USE_THIRD_PARTY_CONTENT'}}}, soft=True); print('OK haklar')
    # 2) uygulama bilgisi: alt başlık, gizlilik, kategori
    info = [i for i in api('GET', f'/v1/apps/{aid}/appInfos')['data'] if i['attributes']['state'] != 'READY_FOR_DISTRIBUTION'][0]; iid = info['id']
    for l in api('GET', f'/v1/appInfos/{iid}/appInfoLocalizations')['data']:
        if l['attributes']['locale'] == 'tr':
            api('PATCH', f'/v1/appInfoLocalizations/{l["id"]}', {'data': {'type': 'appInfoLocalizations', 'id': l['id'], 'attributes': {'subtitle': M['subtitle'], 'privacyPolicyUrl': M['privacyPolicyUrl']}}}); print('OK altbaslik+gizlilik')
    kategori(api, iid)
    # 3) yaş derecesi: tek istekte bütün sorular
    yas(api, iid)
    # 4) sürüm: metinler, telif, build
    ver = [v for v in api('GET', f'/v1/apps/{aid}/appStoreVersions')['data'] if v['attributes']['appStoreState'] in ('PREPARE_FOR_SUBMISSION', 'DEVELOPER_REJECTED', 'REJECTED', 'METADATA_REJECTED')][0]; vid = ver['id']
    api('PATCH', f'/v1/appStoreVersions/{vid}', {'data': {'type': 'appStoreVersions', 'id': vid, 'attributes': {'copyright': M['copyright']}}}); print('OK telif')
    loc = [l for l in api('GET', f'/v1/appStoreVersions/{vid}/appStoreVersionLocalizations')['data'] if l['attributes']['locale'] == 'tr'][0]; lid = loc['id']
    api('PATCH', f'/v1/appStoreVersionLocalizations/{lid}', {'data': {'type': 'appStoreVersionLocalizations', 'id': lid, 'attributes': {k: M[k] for k in ('description', 'keywords', 'promotionalText', 'supportUrl', 'marketingUrl')}}}); print('OK metinler')
    bs = api('GET', f'/v1/builds?filter[app]={aid}&filter[processingState]=VALID&sort=-uploadedDate&limit=1')['data']
    if bs:
        api('PATCH', f'/v1/appStoreVersions/{vid}/relationships/build', {'data': {'type': 'builds', 'id': bs[0]['id']}}); print('OK build', bs[0]['attributes']['version'])
    # 5) inceleme notu (iletişim bilgisini kullanıcı girer)
    note = ('44 tek dokunuşla oynanan bir oyundur; giriş yapmadan tüm özellikler denenebilir, demo hesabı gerekmez. '
            'Ayarlar > Hesap bölümünde isteğe bağlı Apple ile giriş ve Hesabımı sil seçenekleri bulunur. '
            'Ödüllü reklamlar yalnızca oyuncu isterse gösterilir (can/devam). / '
            '44 is a one-tap game; everything works without signing in, so no demo account is needed. '
            'Optional Sign in with Apple and account deletion are in Settings > Account. '
            'Rewarded ads are shown only when the player chooses (extra life/continue).')
    rd = api('GET', f'/v1/appStoreVersions/{vid}/appStoreReviewDetail', soft=True)
    if rd and rd.get('data'):
        api('PATCH', f'/v1/appStoreReviewDetails/{rd["data"]["id"]}', {'data': {'type': 'appStoreReviewDetails', 'id': rd['data']['id'], 'attributes': {'notes': note, 'demoAccountRequired': False}}})
    else:
        api('POST', '/v1/appStoreReviewDetails', {'data': {'type': 'appStoreReviewDetails', 'attributes': {'notes': note, 'demoAccountRequired': False}, 'relationships': {'appStoreVersion': rel('appStoreVersions', vid)}}})
    print('OK inceleme notu')
    # 6) ekran görüntüleri (6.9")
    sets = api('GET', f'/v1/appStoreVersionLocalizations/{lid}/appScreenshotSets')['data']
    st = [s for s in sets if s['attributes']['screenshotDisplayType'] == 'APP_IPHONE_67']
    if st:
        sid = st[0]['id']
    else:
        sid = api('POST', '/v1/appScreenshotSets', {'data': {'type': 'appScreenshotSets', 'attributes': {'screenshotDisplayType': 'APP_IPHONE_67'}, 'relationships': {'appStoreVersionLocalization': rel('appStoreVersionLocalizations', lid)}}})['data']['id']
    for old in api('GET', f'/v1/appScreenshotSets/{sid}/appScreenshots')['data']:
        api('DELETE', f'/v1/appScreenshots/{old["id"]}')
    for f in sorted(glob.glob(os.path.join(ROOT, 'magaza', 'ekran-*.png'))):
        b = open(f, 'rb').read()
        r = api('POST', '/v1/appScreenshots', {'data': {'type': 'appScreenshots', 'attributes': {'fileName': os.path.basename(f), 'fileSize': len(b)}, 'relationships': {'appScreenshotSet': rel('appScreenshotSets', sid)}}})['data']
        for op in r['attributes']['uploadOperations']:
            h = {x['name']: x['value'] for x in op['requestHeaders']}
            u = requests.request(op['method'], op['url'], headers=h, data=b[op['offset']:op['offset'] + op['length']]); u.raise_for_status()
        api('PATCH', f'/v1/appScreenshots/{r["id"]}', {'data': {'type': 'appScreenshots', 'id': r['id'], 'attributes': {'uploaded': True, 'sourceFileChecksum': hashlib.md5(b).hexdigest()}}})
        print('OK ekran', os.path.basename(f))
    # 7) fiyat: ücretsiz
    pts = api('GET', f'/v1/apps/{aid}/appPricePoints?filter[territory]=USA&limit=200')['data']
    free = [p for p in pts if float(p['attributes']['customerPrice']) == 0]
    if free:
        r = api('POST', '/v1/appPriceSchedules', {'data': {'type': 'appPriceSchedules', 'relationships': {'app': rel('apps', aid), 'baseTerritory': rel('territories', 'USA'), 'manualPrices': {'data': [{'type': 'appPrices', 'id': '${p0}'}]}}},
                                                  'included': [{'type': 'appPrices', 'id': '${p0}', 'attributes': {'startDate': None}, 'relationships': {'appPricePoint': rel('appPricePoints', free[0]['id'])}}]}, soft=True)
        print('OK fiyat ucretsiz' if r is not None else '?? fiyat')
    # 8) satış ülkeleri: hepsi
    ter = []; nxt = '/v1/territories?limit=200'
    while nxt:
        j = api('GET', nxt); ter += [t['id'] for t in j['data']]; nxt = j.get('links', {}).get('next')
    inc = [{'type': 'territoryAvailabilities', 'id': '${t%d}' % i, 'attributes': {'available': True, 'releaseDate': None, 'preOrderEnabled': False}, 'relationships': {'territory': rel('territories', t)}} for i, t in enumerate(ter)]
    r = api('POST', '/v2/appAvailabilities', {'data': {'type': 'appAvailabilities', 'attributes': {'availableInNewTerritories': True}, 'relationships': {'app': rel('apps', aid), 'territoryAvailabilities': {'data': [{'type': 'territoryAvailabilities', 'id': x['id']} for x in inc]}}}, 'included': inc}, soft=True)
    print('OK ulkeler', len(ter) if r is not None else '??')
    print('BITTI')


STR = ['alcoholTobaccoOrDrugUseOrReferences', 'contests', 'gamblingSimulated', 'gunsOrOtherWeapons', 'medicalOrTreatmentInformation',
       'profanityOrCrudeHumor', 'sexualContentGraphicAndNudity', 'sexualContentOrNudity', 'horrorOrFearThemes', 'matureOrSuggestiveThemes',
       'violenceCartoonOrFantasy', 'violenceRealisticProlongedGraphicOrSadistic', 'violenceRealistic']
BOOL = ['datingAndRelationships', 'gambling', 'healthOrWellnessTopics', 'lootBox', 'messagingAndChat', 'parentalControls', 'ageAssurance',
        'sharedLocation', 'socialMedia', 'socialMediaAgeRestricted', 'unrestrictedWebAccess', 'userGeneratedContent']


def kategori(api, iid):
    rel = lambda t, i: {'data': {'type': t, 'id': i}}
    r = api('PATCH', f'/v1/appInfos/{iid}', {'data': {'type': 'appInfos', 'id': iid, 'relationships': {'primaryCategory': rel('appCategories', 'GAMES'), 'primarySubcategoryOne': rel('appCategories', 'GAMES_CASUAL'), 'primarySubcategoryTwo': rel('appCategories', 'GAMES_ACTION')}}}, soft=True)
    print('OK kategori' if r is not None else '?? kategori')


def yas(api, iid):
    arid = api('GET', f'/v1/appInfos/{iid}/ageRatingDeclaration')['data']['id']
    at = {k: 'NONE' for k in STR}; at.update({k: False for k in BOOL}); at['advertising'] = True
    r = api('PATCH', f'/v1/ageRatingDeclarations/{arid}', {'data': {'type': 'ageRatingDeclarations', 'id': arid, 'attributes': at}}, soft=True)
    if r is None:
        at.pop('socialMediaAgeRestricted')
        r = api('PATCH', f'/v1/ageRatingDeclarations/{arid}', {'data': {'type': 'ageRatingDeclarations', 'id': arid, 'attributes': at}}, soft=True)
    print('OK yas derecesi' if r is not None else '?? yas derecesi')


def duzelt(g):
    api = g['api']; aid = g['app']()['id']
    iid = [i for i in api('GET', f'/v1/apps/{aid}/appInfos')['data'] if i['attributes']['state'] != 'READY_FOR_DISTRIBUTION'][0]['id']
    kategori(api, iid); yas(api, iid)
    i = api('GET', f'/v1/appInfos/{iid}')['data']['attributes']; print('YAS', i.get('appStoreAgeRating'))
    print('BITTI')


def cin(g):
    api = g['api']; aid = g['app']()['id']
    av = api('GET', f'/v1/apps/{aid}/appAvailabilityV2')['data']['id']
    nxt = f'/v2/appAvailabilities/{av}/territoryAvailabilities?include=territory&limit=200'
    hit = None
    while nxt:
        j = api('GET', nxt)
        for t in j['data']:
            if t['relationships']['territory']['data']['id'] == 'CHN':
                hit = t
        nxt = j.get('links', {}).get('next')
    if not hit:
        print('?? CHN bulunamadi'); return
    api('PATCH', f'/v1/territoryAvailabilities/{hit["id"]}', {'data': {'type': 'territoryAvailabilities', 'id': hit['id'], 'attributes': {'available': False}}})
    print('OK Cin kaldirildi'); print('BITTI')


def notlar(g):
    api = g['api']; ROOT = g['ROOT']; aid = g['app']()['id']
    t = open(os.path.join(ROOT, 'magaza', 'inceleme.txt')).read().replace('{VIDEO}', os.environ.get('VIDEO', '').strip() or 'attached to the reply message').strip()
    vid = [v for v in api('GET', f'/v1/apps/{aid}/appStoreVersions')['data'] if v['attributes']['versionString'] == '1.0'][0]['id']
    rd = api('GET', f'/v1/appStoreVersions/{vid}/appStoreReviewDetail')['data']
    api('PATCH', f'/v1/appStoreReviewDetails/{rd["id"]}', {'data': {'type': 'appStoreReviewDetails', 'id': rd['id'], 'attributes': {'notes': t[:4000]}}})
    print('OK notlar', len(t)); print('BITTI')


def yeniden(g):
    api = g['api']; aid = g['app']()['id']
    subs = api('GET', f'/v1/reviewSubmissions?filter[app]={aid}&filter[platform]=IOS&limit=10')['data']
    for s in subs:
        print('SUB', s['id'], s['attributes'].get('state'))
    s = [x for x in subs if x['attributes'].get('state') == 'UNRESOLVED_ISSUES']
    if not s:
        print('?? cozulmemis basvuru yok'); return
    sid = s[0]['id']
    for it in api('GET', f'/v1/reviewSubmissions/{sid}/items')['data']:
        print('ITEM', it['id'], it['attributes'])
        if not it['attributes'].get('resolved'):
            r = api('PATCH', f'/v1/reviewSubmissionItems/{it["id"]}', {'data': {'type': 'reviewSubmissionItems', 'id': it['id'], 'attributes': {'resolved': True}}}, soft=True)
            print('OK cozuldu' if r is not None else '?? cozuldu isaretlenemedi')
    r = api('PATCH', f'/v1/reviewSubmissions/{sid}', {'data': {'type': 'reviewSubmissions', 'id': sid, 'attributes': {'submitted': True}}}, soft=True)
    print('OK yeniden gonderildi' if r is not None else '?? gonderilemedi')
    for x in api('GET', f'/v1/reviewSubmissions?filter[app]={aid}&filter[platform]=IOS&limit=3')['data']:
        print('SON', x['attributes'].get('state'))
    print('BITTI')


def aday(g):
    api = g['api']; ROOT = g['ROOT']; aid = g['app']()['id']
    rd = lambda f: open(os.path.join(ROOT, 'magaza', f)).read().strip()
    for n in (api('GET', f'/v1/nominations?filter[relatedApps]={aid}&filter[state]=DRAFT,SUBMITTED&limit=20', soft=True) or {}).get('data', []):
        print('VAR', n['id'], n['attributes'].get('name'), n['attributes'].get('state'))
    at = {'name': '44 - Launch', 'type': 'APP_LAUNCH', 'description': rd('aday.txt'), 'notes': rd('aday-not.txt'),
          'publishStartDate': (__import__('datetime').datetime.utcnow()+__import__('datetime').timedelta(days=2)).strftime('%Y-%m-%dT00:00:00Z'), 'deviceFamilies': ['IPHONE'], 'locales': ['tr'],
          'supplementalMaterialsUris': ['https://youtube.com/shorts/DeTSilQDkBc'],
          'hasInAppEvents': False, 'launchInSelectMarketsFirst': False, 'preOrderEnabled': False, 'submitted': False}
    rel = {'relatedApps': {'data': [{'type': 'apps', 'id': aid}]}}
    r = api('POST', '/v1/nominations', {'data': {'type': 'nominations', 'attributes': at, 'relationships': rel}}, soft=True)
    if r is None:
        print('?? taslak olusturulamadi'); return
    nid = r['data']['id']; print('OK taslak', nid)
    r = api('PATCH', f'/v1/nominations/{nid}', {'data': {'type': 'nominations', 'id': nid, 'attributes': {'submitted': True}}}, soft=True)
    print('OK gonderildi' if r is not None else '?? gonderilemedi (taslak duruyor)')
    print('BITTI')


# Uygulama içi ürünler: Destekçi Paketi (kalıcı) ve Çay ısmarla (tüketilir). Tekrar çalıştırmak güvenli.
URUNLER = [
    {'pid': 'com.yaylacigames.game44.destekci', 'tip': 'NON_CONSUMABLE', 'fiyat': 99.99, 'ref': 'Destekci Paketi',
     'ad': 'Destekçi Paketi', 'acik': 'Reklamsız ödül, sınırsız can, Altın Kayısı topu',
     'not': 'One-time supporter pack. Unlocks: rewards without watching ads, unlimited lives, the exclusive "Golden Apricot" ball and a heart badge. Open Settings (gear icon) > Destek ol > Destekci ol. Restore button is on the same screen.'},
    {'pid': 'com.yaylacigames.game44.cay', 'tip': 'CONSUMABLE', 'fiyat': 19.99, 'ref': 'Cay ismarla',
     'ad': 'Bize bir çay ısmarla', 'acik': 'Geliştiricilere küçük bir teşekkür',
     'not': 'A tip for the two developers ("buy us a tea"). It unlocks nothing; the game shows a thank-you message and counts the teas. Open Settings (gear icon) > Destek ol > Cay ismarla.'},
]


def urunler(g):
    api = g['api']; ROOT = g['ROOT']; aid = g['app']()['id']
    rel = lambda t, i: {'data': {'type': t, 'id': i}}
    shot = open(os.path.join(ROOT, 'magaza', 'urun-inceleme.png'), 'rb').read()
    # Çin hariç bütün ülkeler (uygulama da Çin'de yok)
    ter, nxt = [], '/v1/territories?limit=200'
    while nxt:
        j = api('GET', nxt); ter += [t['id'] for t in j['data']]; nxt = j.get('links', {}).get('next')
    ter = [t for t in ter if t != 'CHN']
    for u in URUNLER:
        ex = api('GET', f'/v1/apps/{aid}/inAppPurchasesV2?filter[productId]={u["pid"]}&limit=5')['data']
        if ex:
            iid = ex[0]['id']; print('VAR', u['pid'], ex[0]['attributes'].get('state'))
        else:
            iid = api('POST', '/v2/inAppPurchases', {'data': {'type': 'inAppPurchases', 'attributes': {
                'name': u['ref'], 'productId': u['pid'], 'inAppPurchaseType': u['tip'], 'reviewNote': u['not'], 'familySharable': False},
                'relationships': {'app': rel('apps', aid)}}})['data']['id']
            print('OK urun', u['pid'], iid)
        # Türkçe ad ve açıklama
        locs = api('GET', f'/v2/inAppPurchases/{iid}/inAppPurchaseLocalizations')['data']
        if not any(l['attributes']['locale'] == 'tr' for l in locs):
            api('POST', '/v1/inAppPurchaseLocalizations', {'data': {'type': 'inAppPurchaseLocalizations',
                'attributes': {'locale': 'tr', 'name': u['ad'], 'description': u['acik']}, 'relationships': {'inAppPurchaseV2': rel('inAppPurchases', iid)}}})
            print('OK yerellestirme', u['pid'])
        # fiyat: Türkiye taban ülke, diğer ülkeler Apple'ın eşdeğer fiyatı
        pp, nxt, hit = None, f'/v2/inAppPurchases/{iid}/pricePoints?filter[territory]=TUR&limit=200', None
        near = []
        while nxt and not hit:
            j = api('GET', nxt)
            for p in j['data']:
                c = float(p['attributes']['customerPrice']); near.append(c)
                if abs(c - u['fiyat']) < 0.001: hit = p['id']
            nxt = j.get('links', {}).get('next')
        if not hit:
            print('?? fiyat bulunamadi', u['fiyat'], 'yakinlar:', sorted(near, key=lambda c: abs(c - u['fiyat']))[:6]); continue
        r = api('POST', '/v1/inAppPurchasePriceSchedules', {'data': {'type': 'inAppPurchasePriceSchedules', 'relationships': {
            'inAppPurchase': rel('inAppPurchases', iid), 'baseTerritory': rel('territories', 'TUR'),
            'manualPrices': {'data': [{'type': 'inAppPurchasePrices', 'id': '${p0}'}]}}},
            'included': [{'type': 'inAppPurchasePrices', 'id': '${p0}', 'attributes': {'startDate': None},
                          'relationships': {'inAppPurchasePricePoint': rel('inAppPurchasePricePoints', hit)}}]}, soft=True)
        print('OK fiyat' if r is not None else '?? fiyat yazilamadi', u['pid'], u['fiyat'])
        r = api('POST', '/v1/inAppPurchaseAvailabilities', {'data': {'type': 'inAppPurchaseAvailabilities', 'attributes': {'availableInNewTerritories': True},
            'relationships': {'inAppPurchase': rel('inAppPurchases', iid), 'availableTerritories': {'data': [{'type': 'territories', 'id': t} for t in ter]}}}}, soft=True)
        print('OK ulkeler' if r is not None else '?? ulkeler yazilamadi', len(ter))
        # inceleme ekran görüntüsü
        cur = api('GET', f'/v2/inAppPurchases/{iid}/appStoreReviewScreenshot', soft=True)
        if not (cur and cur.get('data')):
            r = api('POST', '/v1/inAppPurchaseAppStoreReviewScreenshots', {'data': {'type': 'inAppPurchaseAppStoreReviewScreenshots',
                'attributes': {'fileName': 'urun-inceleme.png', 'fileSize': len(shot)}, 'relationships': {'inAppPurchaseV2': rel('inAppPurchases', iid)}}})['data']
            for op in r['attributes']['uploadOperations']:
                h = {x['name']: x['value'] for x in op['requestHeaders']}
                q = requests.request(op['method'], op['url'], headers=h, data=shot[op['offset']:op['offset'] + op['length']]); q.raise_for_status()
            api('PATCH', f'/v1/inAppPurchaseAppStoreReviewScreenshots/{r["id"]}', {'data': {'type': 'inAppPurchaseAppStoreReviewScreenshots', 'id': r['id'],
                'attributes': {'uploaded': True, 'sourceFileChecksum': hashlib.md5(shot).hexdigest()}}})
            print('OK inceleme gorseli', u['pid'])
        st = api('GET', f'/v2/inAppPurchases/{iid}')['data']['attributes'].get('state')
        print('DURUM', u['pid'], st)
    print('BITTI')


# İngilizce (en-US) mağaza sayfası ve ürün adları. Sürüm metinleri yalnızca düzenlenebilir bir sürüm varken yazılabilir.
def ingilizce(g):
    api = g['api']; ROOT = g['ROOT']; aid = g['app']()['id']; L = 'en-US'
    E = json.load(open(os.path.join(ROOT, 'magaza', 'en.json')))
    rel = lambda t, i: {'data': {'type': t, 'id': i}}
    # 1) ürünler
    for pid, (ad, acik) in E['iap'].items():
        ex = api('GET', f'/v1/apps/{aid}/inAppPurchasesV2?filter[productId]={pid}&limit=5')['data']
        if not ex: print('?? urun yok', pid); continue
        iid = ex[0]['id']; at = {'name': ad, 'description': acik}
        cur = [l for l in api('GET', f'/v2/inAppPurchases/{iid}/inAppPurchaseLocalizations')['data'] if l['attributes']['locale'] == L]
        if cur: api('PATCH', f'/v1/inAppPurchaseLocalizations/{cur[0]["id"]}', {'data': {'type': 'inAppPurchaseLocalizations', 'id': cur[0]['id'], 'attributes': at}})
        else: api('POST', '/v1/inAppPurchaseLocalizations', {'data': {'type': 'inAppPurchaseLocalizations', 'attributes': {'locale': L, **at}, 'relationships': {'inAppPurchaseV2': rel('inAppPurchases', iid)}}})
        print('OK urun ingilizce', pid)
    # 2) uygulama adı + alt başlık (düzenlenebilir appInfo gerekir)
    infos = [i for i in api('GET', f'/v1/apps/{aid}/appInfos')['data'] if i['attributes'].get('appStoreState', i['attributes'].get('state')) in ('PREPARE_FOR_SUBMISSION', 'DEVELOPER_REJECTED', 'REJECTED', 'METADATA_REJECTED')]
    if not infos:
        print('BEKLE: duzenlenebilir surum yok (1.2 incelemede). Ad/alt baslik/aciklama yeni surum acilinca yazilacak.')
    else:
        iid = infos[0]['id']; at = {'name': E['name'], 'subtitle': E['subtitle'], 'privacyPolicyUrl': E['privacyPolicyUrl']}
        cur = [l for l in api('GET', f'/v1/appInfos/{iid}/appInfoLocalizations')['data'] if l['attributes']['locale'] == L]
        if cur: r = api('PATCH', f'/v1/appInfoLocalizations/{cur[0]["id"]}', {'data': {'type': 'appInfoLocalizations', 'id': cur[0]['id'], 'attributes': at}}, soft=True)
        else: r = api('POST', '/v1/appInfoLocalizations', {'data': {'type': 'appInfoLocalizations', 'attributes': {'locale': L, **at}, 'relationships': {'appInfo': rel('appInfos', iid)}}}, soft=True)
        if r is None:  # ad alınmışsa Türkçe adla dene
            tr = [l for l in api('GET', f'/v1/appInfos/{iid}/appInfoLocalizations')['data'] if l['attributes']['locale'] == 'tr'][0]['attributes']['name']
            at['name'] = tr
            cur = [l for l in api('GET', f'/v1/appInfos/{iid}/appInfoLocalizations')['data'] if l['attributes']['locale'] == L]
            if cur: api('PATCH', f'/v1/appInfoLocalizations/{cur[0]["id"]}', {'data': {'type': 'appInfoLocalizations', 'id': cur[0]['id'], 'attributes': at}})
            else: api('POST', '/v1/appInfoLocalizations', {'data': {'type': 'appInfoLocalizations', 'attributes': {'locale': L, **at}, 'relationships': {'appInfo': rel('appInfos', iid)}}})
        print('OK ad+altbaslik', at['name'])
    # 3) sürüm metinleri
    vs = [v for v in api('GET', f'/v1/apps/{aid}/appStoreVersions')['data'] if v['attributes']['appStoreState'] in ('PREPARE_FOR_SUBMISSION', 'DEVELOPER_REJECTED', 'REJECTED', 'METADATA_REJECTED')]
    if vs:
        vid = vs[0]['id']; at = {k: E[k] for k in ('description', 'keywords', 'promotionalText', 'supportUrl', 'marketingUrl')}
        cur = [l for l in api('GET', f'/v1/appStoreVersions/{vid}/appStoreVersionLocalizations')['data'] if l['attributes']['locale'] == L]
        if cur: api('PATCH', f'/v1/appStoreVersionLocalizations/{cur[0]["id"]}', {'data': {'type': 'appStoreVersionLocalizations', 'id': cur[0]['id'], 'attributes': at}})
        else: api('POST', '/v1/appStoreVersionLocalizations', {'data': {'type': 'appStoreVersionLocalizations', 'attributes': {'locale': L, **at}, 'relationships': {'appStoreVersion': rel('appStoreVersions', vid)}}})
        print('OK surum metinleri', vs[0]['attributes']['versionString'])
    print('BITTI')


GC_BOARDS = [('tas', 'Taş', 'Stone'), ('yol', 'Yol', 'Road'), ('halka', 'Halka', 'Ring')]


def gamecenter(g):
    """Game Center'ı açar ve her oyun için 'en iyi skor' sıralaması kurar (tr + en). Tekrar çalıştırmak güvenlidir."""
    api = g['api']; a = g['app'](); aid = a['id']
    rel = lambda t, i: {'data': {'type': t, 'id': i}}
    d = api('GET', f'/v1/apps/{aid}/gameCenterDetail', soft=True)
    if d and d.get('data'):
        did = d['data']['id']; print('Game Center zaten acik', did)
    else:
        did = api('POST', '/v1/gameCenterDetails', {'data': {'type': 'gameCenterDetails', 'relationships': {'app': rel('apps', aid)}}})['data']['id']
        print('OK Game Center acildi', did)
    have = {}
    for lb in api('GET', f'/v1/gameCenterDetails/{did}/gameCenterLeaderboards?limit=50')['data']:
        have[lb['attributes']['vendorIdentifier']] = lb['id']
    for k, tr, en in GC_BOARDS:
        vid = 'com.yaylacigames.game44.' + k
        if vid in have:
            lid = have[vid]; print('var', vid)
        else:
            lid = api('POST', '/v1/gameCenterLeaderboards', {'data': {'type': 'gameCenterLeaderboards', 'attributes': {
                'referenceName': '44 ' + tr, 'vendorIdentifier': vid, 'defaultFormatter': 'INTEGER',
                'submissionType': 'BEST_SCORE', 'scoreSortType': 'DESC', 'scoreRangeStart': '0', 'scoreRangeEnd': '1000000'},
                'relationships': {'gameCenterDetail': rel('gameCenterDetails', did)}}})['data']['id']
            print('OK siralama', vid, lid)
        locs = {l['attributes']['locale'] for l in api('GET', f'/v1/gameCenterLeaderboards/{lid}/localizations')['data']}
        for loc, name, suf in (('tr', tr, ' puan'), ('en-US', en, ' pts')):
            if loc in locs:
                continue
            api('POST', '/v1/gameCenterLeaderboardLocalizations', {'data': {'type': 'gameCenterLeaderboardLocalizations', 'attributes': {
                'locale': loc, 'name': name, 'formatterSuffix': suf, 'formatterSuffixSingular': suf},
                'relationships': {'gameCenterLeaderboard': rel('gameCenterLeaderboards', lid)}}}, soft=True)
            print('OK dil', vid, loc)
    print('Game Center hazir')


def gckesif(g):
    """Salt okuma: 1.4 sürümü ve Game Center bağlantılarını yazdırır."""
    api = g['api']; a = g['app'](); aid = a['id']
    ver = [v for v in api('GET', f'/v1/apps/{aid}/appStoreVersions')['data'] if v['attributes']['versionString'] == '1.4'][0]
    vid = ver['id']; print('VER', vid, ver['attributes']['appStoreState'])
    for p in [f'/v1/appStoreVersions/{vid}/gameCenterAppVersion', f'/v1/apps/{aid}/gameCenterDetail?include=gameCenterAppVersions,defaultLeaderboard',
              f'/v1/apps/{aid}/reviewSubmissions?limit=5']:
        r = api('GET', p, soft=True)
        print('GET', p, '->', __import__('json').dumps(r)[:1500] if r else r)
    d = api('GET', f'/v1/apps/{aid}/gameCenterDetail', soft=True)
    if d and d.get('data'):
        did = d['data']['id']
        for lb in api('GET', f'/v1/gameCenterDetails/{did}/gameCenterLeaderboards?limit=10')['data']:
            print('LB', lb['id'], lb['attributes'].get('vendorIdentifier'), lb['attributes'].get('archived'))
            r = api('GET', f'/v1/gameCenterLeaderboards/{lb["id"]}/versions', soft=True)
            print('  versions', __import__('json').dumps(r)[:600] if r else r)
            r = api('GET', f'/v1/gameCenterLeaderboards/{lb["id"]}/releases', soft=True)
            print('  releases', __import__('json').dumps(r)[:400] if r else r)


def gcsurum(g):
    """Game Center'ı 1.4 sürümüne bağlar ve sıralamaları sürümle birlikte yayına hazırlar."""
    import json as J
    api = g['api']; a = g['app'](); aid = a['id']
    rel = lambda t, i: {'data': {'type': t, 'id': i}}
    ver = [v for v in api('GET', f'/v1/apps/{aid}/appStoreVersions')['data'] if v['attributes']['versionString'] == '1.4'][0]; vid = ver['id']
    did = api('GET', f'/v1/apps/{aid}/gameCenterDetail')['data']['id']
    cur = api('GET', f'/v1/appStoreVersions/{vid}/gameCenterAppVersion', soft=True)
    if cur and cur.get('data'):
        gav = cur['data']['id']; print('GC surum zaten bagli', gav)
    else:
        r = api('POST', '/v1/gameCenterAppVersions', {'data': {'type': 'gameCenterAppVersions', 'relationships': {'appStoreVersion': rel('appStoreVersions', vid)}}}, soft=True)
        gav = r and r['data']['id']; print('OK GC surum', gav)
    if gav:
        api('POST', f'/v1/gameCenterDetails/{did}/relationships/gameCenterAppVersions', {'data': [{'type': 'gameCenterAppVersions', 'id': gav}]}, soft=True)
        print('GC detay baglantisi denendi')
    for lb in api('GET', f'/v1/gameCenterDetails/{did}/gameCenterLeaderboards?limit=10')['data']:
        r = api('POST', '/v1/gameCenterLeaderboardReleases', {'data': {'type': 'gameCenterLeaderboardReleases', 'relationships': {
            'gameCenterDetail': rel('gameCenterDetails', did), 'gameCenterLeaderboard': rel('gameCenterLeaderboards', lb['id'])}}}, soft=True)
        print('RELEASE', lb['attributes']['vendorIdentifier'], 'OK' if r else 'olmadi')
    print('SON', J.dumps(api('GET', f'/v1/appStoreVersions/{vid}/gameCenterAppVersion', soft=True))[:300])
