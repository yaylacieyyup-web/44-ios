#!/usr/bin/env python3
"""App Store sayfası: oku (durumu yazdır) / yaz (magaza/ klasöründeki metin ve görselleri yükle)."""
import hashlib, json, os, sys, time, glob
import jwt, requests
API='https://api.appstoreconnect.apple.com'
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUNDLE=json.load(open(os.path.join(ROOT,'ios-config.json')))['bundleId']
def tok():
    k=open(os.environ['KEY_PATH']).read();n=int(time.time())
    return jwt.encode({'iss':os.environ['ISSUER_ID'].strip(),'iat':n,'exp':n+900,'aud':'appstoreconnect-v1'},k,algorithm='ES256',headers={'kid':os.environ['KEY_ID'].strip()})
def api(m,p,body=None,ok=(200,201,204),soft=False):
    u=p if p.startswith('http') else API+p
    r=requests.request(m,u,json=body,headers={'Authorization':'Bearer '+tok()})
    if r.status_code not in ok:
        print('!!',m,p,r.status_code,r.text[:1500])
        if soft:return None
        sys.exit(1)
    return r.json() if r.text else {}
def app():
    return api('GET','/v1/apps?filter[bundleId]='+BUNDLE)['data'][0]
def oku():
    a=app();aid=a['id'];print('APP',aid,json.dumps(a['attributes'],ensure_ascii=False))
    for i in api('GET',f'/v1/apps/{aid}/appInfos')['data']:
        print('INFO',i['id'],json.dumps(i['attributes'],ensure_ascii=False))
        for l in api('GET',f'/v1/appInfos/{i["id"]}/appInfoLocalizations')['data']:print('  INFOLOC',json.dumps(l['attributes'],ensure_ascii=False))
        for rel in ['primaryCategory','primarySubcategoryOne','secondaryCategory']:
            print('  ',rel,api('GET',f'/v1/appInfos/{i["id"]}/{rel}',soft=True))
        ar=api('GET',f'/v1/appInfos/{i["id"]}/ageRatingDeclaration',soft=True)
        if ar:print('  AGE',ar['data']['id'],json.dumps(ar['data']['attributes']))
    for v in api('GET',f'/v1/apps/{aid}/appStoreVersions')['data']:
        print('VER',v['id'],json.dumps(v['attributes'],ensure_ascii=False))
        for l in api('GET',f'/v1/appStoreVersions/{v["id"]}/appStoreVersionLocalizations')['data']:
            print('  VLOC',l['id'],json.dumps(l['attributes'],ensure_ascii=False)[:600])
            for s in api('GET',f'/v1/appStoreVersionLocalizations/{l["id"]}/appScreenshotSets')['data']:print('    SHOTS',s['attributes'])
        print('  BUILD',api('GET',f'/v1/appStoreVersions/{v["id"]}/build',soft=True))
        rd=api('GET',f'/v1/appStoreVersions/{v["id"]}/appStoreReviewDetail',soft=True);print('  REVIEW',rd and {k:(bool(x) if k.startswith('contact') else x) for k,x in rd['data']['attributes'].items()} if rd and rd.get('data') else rd)
    print('PRICE',api('GET',f'/v1/apps/{aid}/appPriceSchedule?include=manualPrices,baseTerritory',soft=True))
    print('AVAIL',api('GET',f'/v2/appAvailabilities/{aid}',soft=True) or api('GET',f'/v1/apps/{aid}/appAvailabilityV2',soft=True))
cmd=sys.argv[1] if len(sys.argv)>1 else 'oku'
if cmd=='oku':oku()
elif cmd=='yaz':
    import magaza_yaz;magaza_yaz.run(globals())
elif cmd=='urunler':
    import magaza_yaz;magaza_yaz.urunler(globals())
elif cmd=='ingilizce':
    import magaza_yaz;magaza_yaz.ingilizce(globals())
elif cmd=='gcsurum':
    import magaza_yaz;magaza_yaz.gcsurum(globals())
elif cmd=='gckesif':
    import magaza_yaz;magaza_yaz.gckesif(globals())
elif cmd=='gamecenter':
    import magaza_yaz;magaza_yaz.gamecenter(globals())
elif cmd=='aday':
    import magaza_yaz;magaza_yaz.aday(globals())
elif cmd=='yeniden':
    import magaza_yaz;magaza_yaz.yeniden(globals())
elif cmd=='notlar':
    import magaza_yaz;magaza_yaz.notlar(globals())
elif cmd=='cin':
    import magaza_yaz;magaza_yaz.cin(globals())
elif cmd=='duzelt':
    import magaza_yaz;magaza_yaz.duzelt(globals())
