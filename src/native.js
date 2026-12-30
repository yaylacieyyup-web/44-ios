// Uygulama köprüsü: oyunun AD.show() çağrısını gerçek AdMob ödüllü reklamına bağlar.
// Kimlikler derlemede ios-config.json'dan gelir (__REWARD_ID__, __AD_TEST__).
import { Capacitor, registerPlugin } from '@capacitor/core';
import { AdMob, RewardAdPluginEvents } from '@capacitor-community/admob';
import { InAppReview } from '@capacitor-community/in-app-review';
import { NativePurchases, PURCHASE_TYPE } from '@capgo/native-purchases';
import { SocialLogin } from '@capgo/capacitor-social-login';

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

// Apple ile giriş: Firebase için ham nonce oyuna, SHA-256 özeti Apple'a gider
async function sha256hex(t) {
  const b = new TextEncoder().encode(t);
  if (crypto && crypto.subtle) {
    const h = await crypto.subtle.digest('SHA-256', b);
    return [...new Uint8Array(h)].map(x => x.toString(16).padStart(2, '0')).join('');
  }
  return sha256js(b);
}
function sha256js(m) {
  const K = [], H = [1779033703, -1150833019, 1013904242, -1521486534, 1359893119, -1694144372, 528734635, 1541459225];
  for (let i = 0, n = 2; i < 64; n++) { let p = true; for (let d = 2; d * d <= n; d++) if (n % d === 0) { p = false; break; } if (p) K[i++] = (Math.cbrt(n) * 2 ** 32) | 0; }
  const l = m.length, w = new Uint8Array(((l + 9 + 63) >> 6) << 6); w.set(m); w[l] = 0x80;
  const dv = new DataView(w.buffer); dv.setUint32(w.length - 4, l * 8);
  const r = (x, n) => (x >>> n) | (x << (32 - n)), W = new Int32Array(64);
  for (let o = 0; o < w.length; o += 64) {
    for (let i = 0; i < 16; i++) W[i] = dv.getInt32(o + i * 4);
    for (let i = 16; i < 64; i++) {
      const a = W[i - 15], b = W[i - 2];
      W[i] = (W[i - 16] + (r(a, 7) ^ r(a, 18) ^ (a >>> 3)) + W[i - 7] + (r(b, 17) ^ r(b, 19) ^ (b >>> 10))) | 0;
    }
    let [A, B, C, D, E, F, G, X] = H;
    for (let i = 0; i < 64; i++) {
      const t1 = (X + (r(E, 6) ^ r(E, 11) ^ r(E, 25)) + ((E & F) ^ (~E & G)) + K[i] + W[i]) | 0;
      const t2 = ((r(A, 2) ^ r(A, 13) ^ r(A, 22)) + ((A & B) ^ (A & C) ^ (B & C))) | 0;
      X = G; G = F; F = E; E = (D + t1) | 0; D = C; C = B; B = A; A = (t1 + t2) | 0;
    }
    [A, B, C, D, E, F, G, X].forEach((v, i) => { H[i] = (H[i] + v) | 0; });
  }
  return H.map(v => (v >>> 0).toString(16).padStart(8, '0')).join('');
}
let slInit = null;
async function apple() {
  slInit = slInit || SocialLogin.initialize({ apple: {} });
  await slInit;
  const a = new Uint8Array(24); crypto.getRandomValues(a);
  const raw = [...a].map(x => x.toString(16).padStart(2, '0')).join('');
  const r = await SocialLogin.login({ provider: 'apple', options: { scopes: ['email', 'name'], nonce: await sha256hex(raw) } });
  const res = (r && r.result) || {};
  if (!res.idToken) throw new Error('APPLE_NO_TOKEN');
  let n = raw;
  try {
    const b = res.idToken.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
    const c = JSON.parse(atob(b + '==='.slice((b.length + 3) % 4)));
    if (!c.nonce) n = '';
  } catch (e) {}
  return { idToken: res.idToken, nonce: n, email: (res.profile && res.profile.email) || '' };
}

// Uygulama içi satın alma (Apple StoreKit 2). Oyun yalnızca bu dört işlevi kullanır.
const PAY_IDS = ['com.yaylacigames.game44.destekci', 'com.yaylacigames.game44.cay'];
const INAPP = { productType: PURCHASE_TYPE.INAPP };
const Pay = {
  ids: PAY_IDS,
  // { id: '₺99,99' } biçiminde mağaza fiyatları; mağazaya ulaşılamazsa boş
  async prices() {
    const r = await NativePurchases.getProducts({ productIdentifiers: PAY_IDS, ...INAPP });
    const o = {};
    for (const p of (r && r.products) || []) o[p.identifier] = p.priceString;
    return o;
  },
  // true: satın alındı · false: oyuncu vazgeçti · hata: başka bir sorun
  async buy(id) {
    try {
      const t = await NativePurchases.purchaseProduct({ productIdentifier: id, quantity: 1, ...INAPP });
      return !!(t && t.transactionId);
    } catch (e) {
      if (/cancel|iptal|userCancel|2\b/i.test(String((e && (e.code || e.message)) || e))) return false;
      throw e;
    }
  },
  // sahip olunan kalıcı ürünler. sync: true yalnızca "Geri yükle" düğmesinde (Apple girişi isteyebilir)
  async owned(sync) {
    if (sync) await NativePurchases.restorePurchases();
    const r = await NativePurchases.getPurchases(INAPP);
    return [...new Set(((r && r.purchases) || []).map(t => t.productIdentifier))];
  },
};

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

// Game Center: sessizce bağlanır, skorları gönderir, Apple'ın sıralama ekranını açar
const GameCenter = registerPlugin('GameCenter');
const GC = {
  on: false, name: '', sp: null,
  signIn() {
    if (!this.sp) this.sp = GameCenter.signIn().then(r => { this.on = !!r.authenticated; this.name = r.name || ''; if (!this.on) this.sp = null; return this.on; }).catch(() => { this.sp = null; return false; });
    return this.sp;
  },
  async submit(game, score) { if (!this.on || !(score > 0)) return false; try { return (await GameCenter.submitScore({ id: 'com.yaylacigames.game44.' + game, score: Math.floor(score) })).sent; } catch (e) { return false; } },
  async show(game) { if (!this.on && !(await this.signIn())) return false; try { return (await GameCenter.showLeaderboard({ id: game ? 'com.yaylacigames.game44.' + game : '' })).shown; } catch (e) { return false; } },
};

if (Capacitor.isNativePlatform()) {
  audioPlayback();
  window.NativePay = Pay;
  window.NativeAd = {
    show,
    apple,
    prep: () => { load(); },
    review: () => InAppReview.requestReview().catch(() => {}),
    privacy: async () => { await init(); await AdMob.showPrivacyOptionsForm(); },
  };
  // izin pencereleri oyuncu menüye geçince (prep) ya da ilk reklamda çıkar
  window.NativeGC = GC;
}
