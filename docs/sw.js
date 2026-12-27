// مَسار: يحفظ ملفات التطبيق ليفتح بلا إنترنت. بيانات المستخدم لا تمر هنا؛ هي في ذاكرة المتصفح على الجهاز.
const CACHE = 'masar-v98-r1';
const CORE = ['./', './index.html', './manifest.webmanifest', './icon-192.png', './gdrive.png', './mihak.js?v=6.17', './mrj.js?v=2.0', './icon-512.png', './apple-touch-icon.png', './favicon-64.png', './guide.html', './pilot.html', './privacy.html', './mark.svg', './mark-light.svg', './icon.svg', './wordmark.svg', './vendor/qrcode.min.js', './vendor/jsQR.min.js',
  './fonts/amiri-arabic-400-normal.woff2', './fonts/UthmanicHafs_V22.ttf', './fonts/amiri-arabic-700-normal.woff2',
  './fonts/ibm-plex-sans-arabic-arabic-400-normal.woff2', './fonts/ibm-plex-sans-arabic-arabic-500-normal.woff2', './fonts/ibm-plex-sans-arabic-arabic-600-normal.woff2', './fonts/ibm-plex-sans-arabic-arabic-700-normal.woff2',
  './fonts/ibm-plex-sans-arabic-latin-400-normal.woff2', './fonts/ibm-plex-sans-arabic-latin-500-normal.woff2', './fonts/ibm-plex-sans-arabic-latin-600-normal.woff2', './fonts/ibm-plex-sans-arabic-latin-700-normal.woff2'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(CORE)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;
  if (/\/lab\.bin$/.test(url.pathname)) return;   // مختبر المنظِّم: لا يُحفظ
  // الصفحة: الشبكة أولًا لتصل التحديثات، ثم المحفوظ عند انقطاع الإنترنت
  if (req.mode === 'navigate') {
    // صفحة التطبيق تُحفظ باسمها، وغيرها (الدليل وغيره) باسمه، ولا يُحفظ أبدًا ردّ خطأ من الخادم
    const isApp = /\/(index\.html)?$/.test(new URL(req.url).pathname), key = isApp ? './index.html' : req;
    e.respondWith(fetch(req).then(res => {
      if (res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(key, copy)); return res; }
      return caches.match(key).then(hit => hit || res);          // خادم GitHub متعثر: افتح النسخة المحفوظة
    }).catch(() => caches.match(key).then(hit => hit || caches.match('./index.html'))));
    return;
  }
  e.respondWith(caches.match(req).then(hit => hit || fetch(req).then(res => { if (res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); } return res; })));
});

/* ===== تذكير مَسار: الإشعار يصل بلا محتوى، والعبارة تُختار هنا على الجهاز ===== */
const PHR = {
  daily: [['موعدك مع رسالتك', 'صفحتان اليوم، وتقترب الغاية مسافة تُرى.'], ['الصفحة بانتظارك', 'عشرون دقيقة هادئة تكفي لفقرة تبقى.'], ['سطرٌ ثم سطر', 'هكذا تُكتب الرسائل العظيمة، وهكذا تُكتب رسالتك.'], ['قلمك أولى بوقتك', 'جلسة قصيرة الآن خير من ساعة مؤجلة.'], ['مجلسك مع العلم', 'اجلس إلى رسالتك قليلًا، فهي تعرف صاحبها.']],
  dawn: [['بعد الفجر', 'أصفى ساعات اليوم، ومبحثك يعرف ذلك.'], ['بركة البكور', 'ساعة الصباح تحمل ما لا تحمله ساعات المساء.']],
  back3: [['القلم حيث تركته', 'لا حاجة إلى بداية جديدة، ابدأ من آخر سطر كتبته.'], ['الطريق ما زال لك', 'جلسة واحدة اليوم تعيد إليك إيقاعك.']],
  back14: [['ما كتبته باقٍ', 'عملك السابق محفوظ لك، وجلسة واحدة تعيد الطريق.']],
  back30: [['رسالتك محفوظة', 'متى عدت وجدتها كما هي، وتستطيع تغيير موعد التذكير من الإعدادات.']],
  done: [['ما كُتب لا يضيع', 'أتممت جلسة اليوم، وما بعدها فضل.']]
};
async function readCtx() { try { const c = await caches.open('masar-ctx'), r = await c.match('./__ctx'); return r ? await r.json() : {}; } catch (e) { return {}; } }
async function nextIdx(k, n) { try { const c = await caches.open('masar-ctx'), r = await c.match('./__rot'), o = r ? await r.json() : {}; const i = ((o[k] || 0) + 1) % n; o[k] = i; await c.put('./__rot', new Response(JSON.stringify(o))); return i; } catch (e) { return Math.floor(Math.random() * n); } }
/* تتعلّم العبارات: يُفتح الإشعار أكثر مع بعضها، فيميل الاختيار إليها، ويبقى لغيرها نصيب يُجرَّب */
async function weights(x) {
  try {
    const c = await caches.open('masar-ctx'), r = await c.match('./__phw'), o = r ? await r.json() : null;
    if (o && Date.now() - o.at < 12 * 3600e3) return o.w || {};
    if (!x.hq) return (o && o.w) || {};
    const j = await fetch(x.hq + '?action=phr').then(r => r.json());
    await c.put('./__phw', new Response(JSON.stringify({ at: Date.now(), w: j.w || {} })));
    return j.w || {};
  } catch (e) { return {}; }
}
async function pickIdx(pool, n, x) {
  if (n < 2) return 0;
  const w = await weights(x);
  try {
    const c = await caches.open('masar-ctx'), r = await c.match('./__rot'), o = r ? await r.json() : {}, prev = o[pool + '_p'];
    const ws = Array.from({ length: n }, (_, i) => i === prev ? 0 : Math.max(.05, w[pool + i] == null ? .5 : w[pool + i]));
    let t = ws.reduce((a, b) => a + b, 0) * Math.random(), i = 0; while (i < n - 1 && (t -= ws[i]) > 0) i++;
    o[pool + '_p'] = i; await c.put('./__rot', new Response(JSON.stringify(o))); return i;
  } catch (e) { return Math.floor(Math.random() * n); }
}
function tell(x, ev, k) {
  if (!x.st || !x.hq) return;
  try { return fetch(x.hq, { method: 'POST', mode: 'no-cors', headers: { 'Content-Type': 'text/plain' }, body: JSON.stringify({ t: 'ev', ev, x: k, tz: x.tz || '', dev: x.dev || '', v: x.v || '', app: 'pwa' }) }).catch(() => {}); } catch (e) {}
}
self.addEventListener('push', e => {
  e.waitUntil((async () => {
    const x = await readCtx(), now = new Date(), d = new Date(now - now.getTimezoneOffset() * 6e4).toISOString().slice(0, 10);
    const gap = x.last ? Math.round((Date.parse(d) - Date.parse(x.last)) / 864e5) : 0;
    if (x.today && x.today !== d) { try { self.navigator.clearAppBadge && self.navigator.clearAppBadge(); } catch (e) {} }   // رقم أمس لا يبقى على الأيقونة
    let pool = 'daily';
    if (x.last === d) pool = 'done';
    else if (gap >= 30) pool = 'back30'; else if (gap >= 14) pool = 'back14'; else if (gap >= 3) pool = 'back3';
    else if (now.getHours() < 8) pool = (await nextIdx('dawnOr', 2)) ? 'dawn' : 'daily';
    const list = PHR[pool], i = await pickIdx(pool, list.length, x), [title, body] = list[i], key = pool + i;
    await self.registration.showNotification(title, { body, icon: './icon-192.png', badge: './icon-192.png', tag: 'masar-daily', lang: 'ar', dir: 'rtl', data: { url: './?do=today&ph=' + key } });
    await tell(x, 'nshow', key);
  })());
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  const url = new URL((e.notification.data && e.notification.data.url) || './', self.registration.scope).href;
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(cs => {
    const c = cs.find(w => w.url.startsWith(self.registration.scope));
    if (c) return c.focus().then(w => w && w.navigate ? w.navigate(url).catch(() => w) : w);
    return self.clients.openWindow(url);
  }));
});
