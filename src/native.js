// Uygulama köprüsü: oyunun AD.show() çağrısını gerçek AdMob ödüllü reklamına bağlar.
// Kimlikler derlemede ios-config.json'dan gelir (__REWARD_ID__, __AD_TEST__).
import { Capacitor } from '@capacitor/core';
import { AdMob, RewardAdPluginEvents } from '@capacitor-community/admob';

const REWARD_ID = __REWARD_ID__;
const TEST = __AD_TEST__;
let initP = null, loaded = false, loading = null;

function init() {
  if (initP) return initP;
  initP = (async () => {
    try {
      const ci = await AdMob.requestConsentInfo();
      if (ci.isConsentFormAvailable && ci.status === 'REQUIRED') await AdMob.showConsentForm();
    } catch (e) {}
    try {
      const t = await AdMob.trackingAuthorizationStatus();
      if (t.status === 'notDetermined') await AdMob.requestTrackingAuthorization();
    } catch (e) {}
    await AdMob.initialize({ initializeForTesting: TEST });
  })().catch(() => {}).finally(() => {
    // izin pencereleri iOS'ta oyun sesini askıya alabilir: kapanınca sesi uyandır
    window.dispatchEvent(new Event('nativewake'));
    setTimeout(() => window.dispatchEvent(new Event('nativewake')), 800);
  });
  return initP;
}

function load() {
  if (loaded) return Promise.resolve(true);
  if (loading) return loading;
  loading = (async () => {
    await init();
    try { await AdMob.prepareRewardVideoAd({ adId: REWARD_ID, isTesting: TEST }); loaded = true; }
    catch (e) { loaded = false; }
    loading = null;
    return loaded;
  })();
  return loading;
}

const wait = (p, ms) => Promise.race([p, new Promise(r => setTimeout(() => r(false), ms))]);

async function show(kind) {
  const ok = await wait(load(), 9000);
  if (!ok) return true; // reklam yoksa (internet yok, dolum yok) oyuncuyu cezalandırma
  loaded = false;
  let rewarded = false, done, closed = new Promise(r => (done = r));
  const hs = [await AdMob.addListener(RewardAdPluginEvents.Dismissed, () => done())];
  try {
    await AdMob.showRewardVideoAd(); // ödül kazanılınca çözülür (reklam hâlâ açıkken)
    rewarded = true;
    await wait(closed, 120000);
  } catch (e) {
    const code = e && (e.code || e.errorMessage || e.message || '');
    // kapatıldıysa ödül yok; gösterilemediyse oyuncuyu cezalandırma
    rewarded = !/CANCELLED/.test(String(code));
  } finally {
    hs.forEach(h => h && h.remove && h.remove());
    setTimeout(load, 1500);
  }
  return rewarded;
}

// iPhone'un sessiz düğmesi açıkken de oyun sesi ve müzik çalsın:
// iOS 17+ için Audio Session API, daha eskiler için ilk dokunuşta sessiz bir <audio> döngüsü
function audioPlayback() {
  try { if (navigator.audioSession) { navigator.audioSession.type = 'playback'; return; } } catch (e) {}
  const a = new Audio('sessiz.mp3');
  a.loop = true; a.setAttribute('playsinline', '');
  const kick = () => { a.play().catch(() => {}); };
  ['touchend', 'pointerup', 'click'].forEach(ev => addEventListener(ev, kick, { once: true, capture: true }));
  document.addEventListener('visibilitychange', () => { if (document.hidden) a.pause(); else kick(); });
}

if (Capacitor.isNativePlatform()) {
  audioPlayback();
  window.NativeAd = {
    show,
    prep: () => { load(); },
    privacy: async () => { await init(); await AdMob.showPrivacyOptionsForm(); },
  };
  // izin pencereleri oyuncu menüye geçince (prep) ya da ilk reklamda çıkar
}
