# 44 · iOS uygulaması

Oyunun web sürümü Capacitor ile iPhone uygulamasına paketlenir. Mac gerekmez; derlemeyi GitHub Actions'ın macOS makineleri yapar.

- `www/` · oyunun kendisi. Kaynak oyundan `python3 scripts/build_www.py` ile üretilir, elle düzenlenmez. three.js ve yazı tipleri içine gömülüdür, oyun internetsiz açılır.
- `src/native.js` · oyunun reklam çağrısını (`AD.show`) AdMob ödüllü reklamına bağlar. Önce gizlilik onayı (UMP), sonra iOS izleme izni (ATT) sorulur.
- `ios-config.json` · paket kimliği, sürüm ve AdMob kimlikleri. `adTest: true` iken Google'ın test reklamları gösterilir.
- `scripts/configure.py` · Info.plist, yalnızca iPhone + dikey ekran, ikon ve açılış ekranı.
- `scripts/asc_sign.py` · CI için geçici App Store imzası; paket kimliği yoksa oluşturur.

## Derleme
- `main`e her gönderimde imzasız simülatör derlemesi yapılır (derleniyor mu kontrolü).
- **Actions → Hazırlık → Run workflow** anahtarları kontrol eder ve paket kimliğini (`com.yaylacigames.game44`) oluşturur.
- **Actions → iOS → Run workflow** imzalı derler ve TestFlight'a yükler.
- Gereken secrets: `APPLE_TEAM_ID`, `ASC_KEY_ID`, `ASC_ISSUER_ID`, `ASC_KEY_P8` (App Store Connect API anahtarı, Admin rolü).

## Gerçek reklamlara geçiş
`ios-config.json` içinde `admobAppId` (`ca-app-pub-…~…`) ve `rewardedId` (`ca-app-pub-…/…`) değerlerini AdMob'daki iOS uygulamasınınkilerle değiştir, `adTest` değerini `false` yap, sonra `python3 scripts/build_www.py` çalıştır.
