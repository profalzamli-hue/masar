/* اكتشاف المراجع المحظورة | محرك الفحص في مَسار
   يعمل على الجهاز: يقرأ ملف Word أو PDF، ويطابق أسماء الكتب والمؤلفين بعد تطبيع الكتابة العربية،
   ثم ينشئ نسخة Word مستقلة: تظليل أصفر للمواضع، وشطب أحمر للمؤكد، دون حذف أي نص ودون لمس الملف الأصلي.
   القائمة الافتراضية لا تصل إلى الجهاز: يرسل الجهاز بصمات قصيرة لعبارات المستند، ويرد الخادم بما طابق منها فقط.
   نص المستند بيانات تُقرأ، ولا يُنفَّذ منه شيء. */
(function (root) {
  'use strict';
  const VERSION = 'mrj-2.0';
  const W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main';
  const XMLNS = 'http://www.w3.org/XML/1998/namespace';
  const LIMIT = { file: 60 * 1024 * 1024, part: 40 * 1024 * 1024, entries: 4000, ratio: 120 };

  /* ---------- التطبيع ---------- */
  const DIAC = /[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]/g;
  function base(s) {
    return String(s || '').normalize('NFKC').toLowerCase().replace(DIAC, '')
      .replace(/[أإآٱ]/g, 'ا').replace(/ى/g, 'ي').replace(/ؤ/g, 'و').replace(/ئ/g, 'ي').replace(/ة/g, 'ه').replace(/ء/g, '')
      .replace(/[٠-٩]/g, d => '٠١٢٣٤٥٦٧٨٩'.indexOf(d)).replace(/[۰-۹]/g, d => '۰۱۲۳۴۵۶۷۸۹'.indexOf(d))
      .replace(/ک/g, 'ك').replace(/ی/g, 'ي');
  }
  /* الكلمة الواحدة: حروف الجر والعطف الملتصقة بأل، ثم أل، وابن وأبو */
  function tok(t) {
    if (!t) return '';
    if (t === 'الله' || t === 'لله' || t === 'والله' || t === 'بالله' || t === 'تالله') return 'الله';
    if (/^عبدال./.test(t) && t.length > 5) { const r = t.slice(5); return 'عبد' + (r === 'له' ? 'الله' : r); }
    let x = t;
    const pm = x.match(/^[وفبلك]{1,2}(ابن|ابو|ابي|ابا|بن)$/); if (pm) x = pm[1];
    if (/^[وف]/.test(x) && /^(ال|لل|بال|كال)/.test(x.slice(1)) && x.length >= 5) x = x.slice(1);
    if (/^لل/.test(x) && x.length >= 5) x = 'ال' + x.slice(2);
    else if (/^[بك]ال/.test(x) && x.length >= 5) x = x.slice(1);
    if (/^ال/.test(x) && x.length >= 4) x = x.slice(2);
    if (x === 'ابن' || x === 'بن' || x === 'ابنه' || x === 'بنت') return x === 'ابنه' || x === 'بنت' ? 'بنت' : 'بن';
    if (x === 'ابو' || x === 'ابي' || x === 'ابا') return 'ابو';
    return x;
  }
  const skel1 = t => t.length >= 4 ? t[0] + t.slice(1).replace(/[اوي]/g, '') : t;
  const TOKRE = /[\p{L}\p{M}\p{N}\u0640]+/gu;
  /* تقطيع نص مع مواضع كل كلمة في الأصل، ودمج «عبد + الاسم» */
  function tokenize(text) {
    const out = []; let m; TOKRE.lastIndex = 0;
    while ((m = TOKRE.exec(text))) {
      const b0 = base(m[0]), n = tok(b0); if (!n) continue;
      /* لا يُعلَّم حرف العطف أو الجر الملتصق: «وبالصواعق» يُظلَّل من «الصواعق» */
      let s0 = m.index; const pm = b0.match(/^([وف]?[بكل]?)(?=ال|ابن|ابو|ابي|ابا)/);
      if (pm && pm[1] && b0.length - pm[1].length >= 3) s0 += letterOff(m[0], pm[1].length);
      out.push({ n, s: s0, e: m.index + m[0].length });
    }
    const r = [];
    for (let i = 0; i < out.length; i++) {
      const a = out[i], b = out[i + 1];
      if (a.n === 'عبد' && b && b.s - a.e <= 2) { r.push({ n: 'عبد' + b.n, s: a.s, e: b.e }); i++; }
      else r.push(a);
    }
    return r;
  }
  /* موضع الحرف رقم k (بعد تخطي علامات التشكيل) داخل الكلمة الأصلية */
  function letterOff(w, k) { let i = 0, c = 0; while (i < w.length && c < k) { i++; while (i < w.length && /[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]/.test(w[i])) i++; c++; } return i; }
  const STOP = new Set(['في', 'من', 'علي', 'الي', 'عن', 'ان', 'او', 'ثم', 'قد', 'لا', 'ما', 'لم', 'لن', 'هذا', 'هذه', 'ذلك', 'تلك', 'ذي', 'تي', 'ذين', 'كان', 'كانت', 'هو', 'هي', 'هم', 'و', 'ف', 'ب', 'ل', 'ك', 'مع', 'بعد', 'قبل', 'عند', 'حتي', 'كل', 'بين', 'غير', 'ص', 'ج', 'ط', 'انظر', 'ينظر', 'قال', 'وقال', 'وانظر', 'the', 'of', 'and', 'in', 'a', 'to']);
  /* ما يُحذف من جانب القائمة فقط: الألقاب وسنوات الوفاة وما بين الأقواس */
  const HON = new Set(['شيخ', 'امام', 'علامه', 'حافظ', 'دكتور', 'د', 'ا', 'اد', 'استاذ', 'محدث', 'فقيه', 'قاضي', 'مفتي', 'رحمه', 'رحمهم', 'رحمها', 'حفظه', 'تعالي', 'متوفي', 'ت', 'ه', 'هـ', 'م', 'سماحه', 'فضيله', 'معالي']);
  function cleanListText(s) {
    return String(s || '').replace(/\([^)]*\)|\[[^\]]*\]|«|»|"|“|”/g, ' ').replace(/^[\s\d٠-٩\-–—.)•·*]+/, '').replace(/[وبل]?شيخ\s+ال[إا]سلام/g, ' ').replace(/(رحمه|رحمهم|رحمها|حفظه)\s*الله(\s*تعالى)?/g, ' ').replace(/\s+/g, ' ').trim();
  }
  const words = s => tokenize(s).map(t => t.n);
  /* خانة المؤلف قد تجمع عدة أسماء أو أدوارًا: «تقديم وترجمة فلان»، «فلان ، فلان»، «فلان تحقيق فلان» */
  function splitAuthors(s) {
    s = cleanListText(s); if (!s) return [];
    return s.replace(/(^|\s)و?(?:تقديم|ترجمة|تعريب|تحقيق|إعداد|اعداد|جمع|تحرير|مراجعة|إشراف|اشراف)\s*[:：]?(?=\s|$)/g, ' | ')
      .split(/\s*[|،,؛;]\s*|\s+و\s+/).map(x => x.trim()).filter(x => x.length > 1);
  }
  const MAXN = 6;

  /* ---------- مفاتيح القائمة ----------
     الدرجة c: مؤكدة (العنوان كاملًا أو الاسم كاملًا)، p: محتملة (تهجئة مقاربة، أو جزء من عنوان، أو الاسم المشتهر) */
  function entryKeys(entry) {
    const K = [], add = (key, tier, role, sk, minW = 2) => {
      if (!key) return; let w = key.split(' ');
      const edge = x => STOP.has(x) || (role === 't' && (x === 'بن' || x === 'ابو' || x === 'بنت'));
      while (w.length && edge(w[0])) w.shift(); while (w.length && edge(w[w.length - 1])) w.pop();
      if (w.length < minW) return;   /* كلمة واحدة لا تميّز كتابًا ولا مؤلفًا: «مع الله» لا تصير «الله» */
      if (w.length > MAXN) w = w.slice(0, MAXN); /* ستّ كلمات من أول العنوان تكفي لتمييزه */
      K.push({ key: w.join(' '), tier: w.length === 1 && tier === 'c' ? 'p' : tier, role, sk: !!sk });
    };
    const t = words(cleanListText(entry.title)).filter(w => w && w.length > 1);
    if (t.length) {
      const full = t.join(' ');
      /* العنوان ذو الكلمتين كثيرًا ما يكون عبارة شائعة («أركان الإيمان»)، فلا يُعلَّم إلا مقترنًا باسم مؤلفه في الفقرة نفسها (الدرجة q) */
      if (t.length >= 2) add(full, t.length === 2 ? (splitAuthors(entry.author).length ? 'q' : 'p') : 'c', 't'); else if (!splitAuthors(entry.author).length) { add('كتاب ' + full, 'p', 't'); add('كتابه ' + full, 'p', 't'); }   /* العنوان ذو الكلمة الواحدة مع مؤلفه يُكتشف بالمؤلف، فلا يُعلَّم كل «كتاب التوحيد» */
      if (t.length >= 3 && full.replace(/ /g, '').length >= 8) add(t.map(skel1).join(' '), 'p', 't', true, 3);
      /* أجزاء العنوان لا تُعلَّم وحدها: تقترن بمؤلفها فقط (q) */
      if (t[0] === 'كتاب' && t.length >= 3) add(t.slice(1).join(' '), 'q', 't', false, 2);
      if (t.length >= 5) { add(t.slice(0, 3).join(' '), 'q', 't', false, 3); add(t.slice(0, 4).join(' '), 'q', 't', false, 3); }
      const pi = t.findIndex((w, i) => i >= 2 && /^(في|علي|عن|الي|من)$/.test(w));
      if (pi >= 2 && pi < t.length - 1 && t.slice(0, pi).join('').length >= 9) add(t.slice(0, pi).join(' '), 'q', 't', false, 3);
    }
    splitAuthors(entry.author).forEach(raw => {
    const a = words(raw).filter(w => w.length > 1 && !HON.has(w) && !/^\d/.test(w));
    if (a.length >= 2) {
      /* اللقب وحده («القرضاوي في فقه الزكاة») لا يُعلَّم إلا مقترنًا بعنوان من كتبه في الفقرة نفسها */
      const last = a[a.length - 1];
      /* الاسم الأول مع اللقب («عمر الأشقر» من «عمر بن سليمان الأشقر») محتمل وحده، ومؤكد مع عنوان من كتبه */
      if (a.length >= 3) { const fl = a.filter(x => x !== 'بن' && x !== 'ابن' && x !== 'بنت'); if (fl.length >= 2 && fl.length < a.length || a.length >= 3) add(a[0] + ' ' + last, 'q', 'a'); }
      if (last.length >= 4 && !GEN.has(last) && !/^عبد/.test(last) && !/^(ابراهيم|اسماعيل|مصطفي|عثمان|سليمان|محمود|يوسف|عبدالله)$/.test(last)) add(last, 'q', 'a', false, 1);
      add(a.join(' '), 'c', 'a'); if (a.join('').length >= 8) add(a.map(skel1).join(' '), 'p', 'a', true);
      /* الاسم المشتهر: من آخر «ابن» بالألف في وسط الاسم إلى آخره، مثل «ابن قيم الجوزية» */
      const br = base(raw), mm = [...br.matchAll(/(?:^|\s)ابن\s/g)].filter(x => x.index > 0).pop();
      if (mm) { const f = words(br.slice(mm.index)).filter(w => !HON.has(w) && !/^\d/.test(w)); if (f.length >= 2 && f.length < a.length) { add(f.join(' '), 'p', 'a'); if (f.length >= 3) add(f.slice(0, 2).join(' '), 'p', 'a'); } }
    }
    });
    const seen = new Set(); return K.filter(x => { if (seen.has(x.key)) return false; seen.add(x.key); return true; });
  }

  /* ألفاظ يكثر دورانها في البحوث الشرعية والإنسانية. العنوان أو الجزء الذي لا يخرج عنها («عقيدة أهل السنة»، «الإيمان باليوم الآخر»، «لا إله إلا الله»)
     عبارةٌ لا عنوان، فلا يُعلَّم إلا إن اقترن باسم مؤلفه في الفقرة نفسها */
  const GEN = new Set(('الله اله الا لا رب رسول رسل نبي انبيا نبيه نبوي نبويه نبوه رساله رسالات وحي محمد صلي عليه وسلم سلام اسلام اسلامي اسلاميه مسلم مسلمه مسلمين مسلمون '
    + 'ايمان مومن مومنين مومنون كفر كفريه كافر كفار شرك توحيد ربوبيه الوهيه عبوديه عقيده عقايد عقدي عقديه سنه سنن جماعه اهل قران قرانيه كريم مجيد حديث احاديث شريف '
    + 'شريعه شرع شرعي شرعيه فقه فقهي فقهيه احكام حكم اصول قواعد مقاصد تفسير علوم علم علما دين ديني دينيه يوم اخر اخره قيامه بعث جنه نار غيب ملايكه كتب قدر قضا '
    + 'خير شر دعوه داعيه دعاه جهاد صلاه زكاه صوم صيام حج عباده عبادات معاملات اخلاق سلوك تربيه تربويه تزكيه نفس قلب روح انسان مجتمع امه دوله تاريخ سيره صحابه '
    + 'تابعين سلف صالح منهج منهاج طريق صراط مستقيم حق باطل هدي هدايه ضلال بدعه بدع حلال حرام واجب فرض نصوص نص دليل ادله كتاب دراسه دراسات بحث بحوث مقدمه '
    + 'مدخل شرح مختصر وجيز معاصر معاصره واقع فكر فكري ثقافه حضاره عربي عربيه لغه اسما صفات ولا برا نفاق منافقين اركان ركن اوليا كرامات معجزات ايات ايه '
    + 'سوره سور اعجاز قصص اصلاح تجديد اجتهاد فتوي فتاوي مذاهب مذهب اربعه خلاف اختلاف نظريه تطبيق ضو ميزان مفهوم مفاهيم اثر اثره اسس مبادي قضايا قضيه '
    + 'عالم عصر حياه موت دنيا رحمه عدل ظلم علاقه وسطيه اعتدال غلو تطرف ارهاب امن وطن مواطنه حقوق مراه اسره طفل شباب').split(' '));
  const CITE_W = new Set(['footnote', 'endnote', 'refs']);
  const CUE_B = /(?:^|[\s(«"“:])(?:[وف]?(?:انظر|ينظر|راجع|يراجع|طالع)|[وف]?(?:كتاب|كتابه|كتابها|كتابهم|كتابي|كتب|مؤلفه|مؤلفات|رسالته|بحثه|مقاله|مقالته|صاحب|مصنف|المصدر|المرجع|مصدر|مرجع|ديوان|سلسلة))\s*[:：]?\s*[«"“(]?\s*$/;
  const CUE_A = /^\s*[»"”)]?\s*[،,:؛]?\s*(?:\(\s*[\d٠-٩]|ص\s*[:.]?\s*[\d٠-٩]|ج\s*[:.]?\s*[\d٠-٩]|[\d٠-٩]+\s*\/\s*[\d٠-٩]+|ط\s*[\d٠-٩]|ط\.|طبعة|دار\s|مكتبة\s|مؤسسة\s|نشر\s|بيروت|القاهرة|الرياض|دمشق|عمان|الكويت|جدة)/;
  const isGeneric = txt => { const w = words(txt); return w.length > 0 && w.every(x => STOP.has(x) || GEN.has(x)); };
  /* ---------- بصمة قصيرة: 48 بتًا، نص Base64 من ثمانية أحرف ---------- */
  function h48(str) {
    let h1 = 0xdeadbeef, h2 = 0x41c6ce57;
    for (let i = 0; i < str.length; i++) { const ch = str.charCodeAt(i); h1 = Math.imul(h1 ^ ch, 2654435761); h2 = Math.imul(h2 ^ ch, 1597334677); }
    h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
    h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
    const b = [(h2 >>> 8) & 255, h2 & 255, (h1 >>> 24) & 255, (h1 >>> 16) & 255, (h1 >>> 8) & 255, h1 & 255];
    const A = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
    return A[b[0] >> 2] + A[((b[0] & 3) << 4) | (b[1] >> 4)] + A[((b[1] & 15) << 2) | (b[2] >> 6)] + A[b[2] & 63] + A[b[3] >> 2] + A[((b[3] & 3) << 4) | (b[4] >> 4)] + A[((b[4] & 15) << 2) | (b[5] >> 6)] + A[b[5] & 63];
  }
  const hashKey = k => h48('mrj1|' + k.key);
  /* صفوف القائمة الافتراضية للخادم: بصمة، رقم البند، الصفة، الدرجة. لا تحمل نصًا */
  /* رقم كل بند عشوائي (32 بتًا) فلا يكشف حجم القائمة ولا ترتيبها. السجل: بصمة 8 + رقم 7 (أساس 36) + صفة + درجة = 17 حرفًا */
  function serverRows(entries, rnd) {
    const rows = [], lens = new Set(), used = new Set();
    const rid = () => { let x; do { x = rnd ? rnd() : (crypto.getRandomValues(new Uint32Array(1))[0] >>> 0); } while (!x || used.has(x)); used.add(x); return x; };
    /* كتب المؤلف الواحد تشترك في رقم واحد: فيقترن عنوانٌ باسم مؤلفه أيًّا كان كتابه، ولا يستنفد مؤلفٌ كثير الكتب حدّ الفحص */
    const gid = new Map(), seenR = new Set();
    entries.forEach((e, n) => { const g = words(e.author || '').join(' ') || '#' + n; if (!gid.has(g)) gid.set(g, rid()); const id = gid.get(g); entryKeys(e).forEach(k => { const row = hashKey(k) + id.toString(36).padStart(7, '0') + (k.sk ? k.role.toUpperCase() : k.role) + k.tier; if (seenR.has(row)) return; seenR.add(row); rows.push(row); lens.add(k.key.split(' ').length); }); });
    for (let i = rows.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [rows[i], rows[j]] = [rows[j], rows[i]]; }
    return { packed: rows.join(''), keys: rows.length, ns: [...lens].sort((a, b) => a - b), n: entries.length };
  }
  /* قائمة المستخدم تبقى على جهازه وتُطابق محليًا */
  function localIndex(entries) {
    const M = new Map(), lens = new Set();
    const gid = new Map();
    entries.forEach((e, i) => { const g = words(e.author || '').join(' ') || '#' + i; if (!gid.has(g)) gid.set(g, 'u' + (gid.size + 1)); e = Object.assign({ _g: gid.get(g) }, e); return entryKeys(e).forEach(k => {
      if (!M.has(k.key)) M.set(k.key, []);
      if (M.get(k.key).some(x => x.eid === e._g && x.role === k.role && x.tier === k.tier)) return;
      M.get(k.key).push({ eid: e._g, role: k.role, tier: k.tier, sk: k.sk, label: k.role === 'a' ? e.author : e.title });
      lens.add(k.key.split(' ').length);
    }); });
    return { M, lens };
  }

  /* ---------- قراءة القوائم: Word بجداول أو فقرات، أو نص ---------- */
  function splitEntry(line) {
    let s = String(line || '').replace(/^[\s\d٠-٩]+[\-–—.)]\s*/, '').replace(/^[•·*\-–]\s*/, '').trim();
    if (!s || s.length < 2) return null;
    let m = s.match(/^(?:المؤلف|مؤلف|الكاتب|author)\s*[:：]\s*(.+)$/i); if (m) return { author: m[1] };
    m = s.match(/^(?:الكتاب|كتاب|العنوان|title)\s*[:：]\s*(.+)$/i); if (m && !/\s[|\t]\s?/.test(m[1])) return { title: m[1] };
    const parts = s.split(/\t|\s[|]\s|\s[—–]\s|\s-\s|\s\/\s/).map(x => x.trim()).filter(Boolean);
    if (parts.length >= 2) return { title: parts[0], author: parts.slice(1).join(' ') };
    m = s.match(/^(.+?)[،,]\s*(?:تأليف|لمؤلفه|للمؤلف|للشيخ|للإمام|للامام)\s*[:：]?\s*(.+)$/); if (m) return { title: m[1], author: m[2] };
    m = s.match(/^(.+?)\s+(?:تأليف|لمؤلفه|للمؤلف)\s*[:：]?\s*(.+)$/); if (m) return { title: m[1], author: m[2] };
    return { title: s };
  }
  function entriesFromRows(rows) {
    if (!rows.length) return [];
    const hdr = rows[0].map(c => base(c));
    let ti = hdr.findIndex(c => /كتاب|عنوان|title|مرجع|مصدر/.test(c) && !/مولف|كاتب|author/.test(c));
    let ai = hdr.findIndex((c, i) => i !== ti && /مولف|كاتب|author/.test(c)); if (ai < 0) ai = hdr.findIndex((c, i) => i !== ti && /اسم/.test(c) && !/كتاب|عنوان/.test(c));
    let body = rows;
    if (ti >= 0 || ai >= 0) body = rows.slice(1); else {
      const w = rows[0].length;
      if (w >= 2) { const num = rows.every(r => /^[\d٠-٩\s.\-]*$/.test(r[0] || '')); ti = num ? 1 : 0; ai = num ? 2 : 1; if (ai >= w) ai = -1; }
    }
    const out = [];
    body.forEach(r => {
      if (ti < 0 && ai < 0) { r.forEach(c => { const e = splitEntry(c); if (e) out.push(e); }); return; }
      const title = ti >= 0 ? (r[ti] || '').trim() : '', author = ai >= 0 ? (r[ai] || '').trim() : '';
      if (title || author) out.push({ title, author });
    });
    return out;
  }
  async function readList(file) {
    const buf = await file.arrayBuffer(), name = file.name || '';
    let entries = [];
    if (/\.docx$/i.test(name) || isZip(buf)) {
      const z = await Zip.read(buf), xml = await z.text('word/document.xml'); if (!xml) throw new Error('docx');
      const doc = parseXml(xml), tbls = [...doc.getElementsByTagNameNS(W, 'tbl')];
      tbls.forEach(tb => {
        const rows = [...tb.getElementsByTagNameNS(W, 'tr')].map(tr => [...tr.getElementsByTagNameNS(W, 'tc')].map(tc => [...tc.getElementsByTagNameNS(W, 'p')].map(p => paraText(p).text).join(' ').trim()));
        entries.push(...entriesFromRows(rows.filter(r => r.some(Boolean))));
      });
      const inTables = entries.length >= 10;   /* إن كانت القائمة في جداول فما خارجها عنوان أو ملحوظة */
      if (!inTables) [...doc.getElementsByTagNameNS(W, 'p')].forEach(p => { if (closest(p, 'tbl')) return; const e = splitEntry(paraText(p).text); if (e) entries.push(e); });
    } else {
      const txt = new TextDecoder().decode(buf);
      const lines = txt.split(/\r?\n/).filter(l => l.trim());
      if (/\.csv$/i.test(name) || lines.every(l => l.includes(','))) entries = entriesFromRows(lines.map(l => l.split(/,(?=(?:[^"]*"[^"]*")*[^"]*$)/).map(c => c.replace(/^"|"$/g, ''))));
      else entries = lines.map(splitEntry).filter(Boolean);
    }
    return dedupeEntries(entries);
  }
  function dedupeEntries(E) {
    const seen = new Set();
    return E.map(e => ({ title: cleanListText(e.title || ''), author: cleanListText(e.author || '') }))
      .filter(e => (e.title || e.author) && !/^(اسم الكتاب|الكتاب|العنوان|المؤلف)$/.test(e.title))
      .filter(e => { const k = words(e.title).join(' ') + '|' + words(e.author).join(' '); if (seen.has(k)) return false; seen.add(k); return true; });
  }
  function parseManual(titles, authors) {
    const E = [];
    String(titles || '').split(/\r?\n/).forEach(l => { const e = splitEntry(l); if (e) E.push(e); });
    String(authors || '').split(/\r?\n/).forEach(l => { const s = cleanListText(l); if (s) E.push({ author: s }); });
    return dedupeEntries(E);
  }

  /* ---------- ZIP: قراءة وكتابة دون مكتبات ---------- */
  const isZip = buf => buf.byteLength > 4 && new DataView(buf).getUint32(0, true) === 0x04034b50;
  const CRC = (() => { const t = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
  function crc32(u8) { let c = 0xFFFFFFFF; for (let i = 0; i < u8.length; i++) c = CRC[(c ^ u8[i]) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; }
  async function inflate(u8, max) {
    if (typeof DecompressionStream === 'undefined') throw new Error('inflate');
    const rd = new Blob([u8]).stream().pipeThrough(new DecompressionStream('deflate-raw')).getReader(); const parts = []; let n = 0;
    for (;;) { const { done, value } = await rd.read(); if (done) break; n += value.length; if (n > max) { try { rd.cancel(); } catch (e) {} throw new Error('toolarge'); } parts.push(value); }
    const out = new Uint8Array(n); let o = 0; parts.forEach(p => { out.set(p, o); o += p.length; }); return out;
  }
  async function deflate(u8) {
    if (typeof CompressionStream === 'undefined') return null;
    return new Uint8Array(await new Response(new Blob([u8]).stream().pipeThrough(new CompressionStream('deflate-raw'))).arrayBuffer());
  }
  const Zip = {
    async read(buf) {
      if (buf.byteLength > LIMIT.file) throw new Error('toolarge');
      const dv = new DataView(buf), u8 = new Uint8Array(buf); let e = -1;
      for (let i = buf.byteLength - 22; i >= Math.max(0, buf.byteLength - 66000); i--) if (dv.getUint32(i, true) === 0x06054b50) { e = i; break; }
      if (e < 0) throw new Error('zip');
      const n = dv.getUint16(e + 10, true); let p = dv.getUint32(e + 16, true); const td = new TextDecoder(), list = [];
      if (n > LIMIT.entries) throw new Error('zip');
      for (let k = 0; k < n; k++) {
        if (p + 46 > buf.byteLength || dv.getUint32(p, true) !== 0x02014b50) throw new Error('zip');
        const flags = dv.getUint16(p + 8, true), meth = dv.getUint16(p + 10, true), time = dv.getUint16(p + 12, true), date = dv.getUint16(p + 14, true), crc = dv.getUint32(p + 16, true), cs = dv.getUint32(p + 20, true), us = dv.getUint32(p + 24, true), nl = dv.getUint16(p + 28, true), xl = dv.getUint16(p + 30, true), cl = dv.getUint16(p + 32, true), off = dv.getUint32(p + 42, true);
        if (p + 46 + nl > buf.byteLength || off + 30 > buf.byteLength || (flags & 1) || (meth !== 0 && meth !== 8)) throw new Error('zip');
        const name = td.decode(u8.subarray(p + 46, p + 46 + nl));
        const ln = dv.getUint16(off + 26, true), lx = dv.getUint16(off + 28, true), ds = off + 30 + ln + lx;
        if (ds + cs > buf.byteLength) throw new Error('zip');
        list.push({ name, flags, meth, time, date, crc, cs, us, data: u8.subarray(ds, ds + cs) });
        p += 46 + nl + xl + cl;
      }
      const by = new Map(list.map(x => [x.name, x]));
      return {
        list, has: nm => by.has(nm),
        async bytes(nm) { const x = by.get(nm); if (!x) return null; if (x.us > LIMIT.part) throw new Error('toolarge'); return x.meth === 0 ? x.data : inflate(x.data, Math.min(LIMIT.part, Math.max(4 * 1024 * 1024, x.cs * LIMIT.ratio))); },
        async text(nm) { const b = await this.bytes(nm); return b ? new TextDecoder().decode(b) : null; }
      };
    },
    /* replace: Map(name → Uint8Array). ما لم يتغير يُنسخ ببياناته المضغوطة كما هو */
    async write(z, replace, add) {
      const te = new TextEncoder(), chunks = [], cent = []; let off = 0;
      const items = z ? z.list.filter(x => !/\/$/.test(x.name)).map(x => ({ x, nu: replace && replace.get(x.name) })) : [];
      (add || []).forEach(([name, data]) => items.push({ x: { name, time: 0, date: 0x5A21 }, nu: data }));
      for (const it of items) {
        let { name, time, date } = it.x, meth, crc, cs, us, data;
        if (it.nu) { us = it.nu.length; crc = crc32(it.nu); const d = await deflate(it.nu); if (d && d.length < us) { meth = 8; data = d; } else { meth = 0; data = it.nu; } cs = data.length; }
        else { meth = it.x.meth; crc = it.x.crc; cs = it.x.cs; us = it.x.us; data = it.x.data; }
        const nb = te.encode(name), lh = new DataView(new ArrayBuffer(30));
        lh.setUint32(0, 0x04034b50, true); lh.setUint16(4, 20, true); lh.setUint16(6, 0x0800, true); lh.setUint16(8, meth, true); lh.setUint16(10, time || 0, true); lh.setUint16(12, date || 0x5A21, true);
        lh.setUint32(14, crc, true); lh.setUint32(18, cs, true); lh.setUint32(22, us, true); lh.setUint16(26, nb.length, true); lh.setUint16(28, 0, true);
        chunks.push(new Uint8Array(lh.buffer), nb, data);
        const ch = new DataView(new ArrayBuffer(46));
        ch.setUint32(0, 0x02014b50, true); ch.setUint16(4, 20, true); ch.setUint16(6, 20, true); ch.setUint16(8, 0x0800, true); ch.setUint16(10, meth, true); ch.setUint16(12, time || 0, true); ch.setUint16(14, date || 0x5A21, true);
        ch.setUint32(16, crc, true); ch.setUint32(20, cs, true); ch.setUint32(24, us, true); ch.setUint16(28, nb.length, true); ch.setUint32(42, off, true);
        cent.push(new Uint8Array(ch.buffer), nb);
        off += 30 + nb.length + data.length;
      }
      const cstart = off; let clen = 0; cent.forEach(c => { clen += c.length; });
      const eo = new DataView(new ArrayBuffer(22)); eo.setUint32(0, 0x06054b50, true); eo.setUint16(8, items.length, true); eo.setUint16(10, items.length, true); eo.setUint32(12, clen, true); eo.setUint32(16, cstart, true);
      return new Blob([...chunks, ...cent, new Uint8Array(eo.buffer)], { type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' });
    }
  };

  /* ---------- XML ---------- */
  function parseXml(s) {
    if (/<!DOCTYPE|<!ENTITY/i.test(s.slice(0, 2000))) throw new Error('xml');
    const d = new DOMParser().parseFromString(s, 'application/xml');
    if (d.getElementsByTagName('parsererror').length) throw new Error('xml');
    return d;
  }
  function serialize(d) { const s = new XMLSerializer().serializeToString(d); return /^<\?xml/.test(s) ? s : '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n' + s; }
  function closest(el, local) { for (let n = el.parentNode; n && n.nodeType === 1; n = n.parentNode) if (n.namespaceURI === W && n.localName === local) return n; return null; }
  function inFallback(el) { for (let n = el.parentNode; n && n.nodeType === 1; n = n.parentNode) if (n.localName === 'Fallback') return true; return false; }
  const isW = (n, l) => n && n.nodeType === 1 && n.namespaceURI === W && n.localName === l;
  /* نص الفقرة وقطعه: كل قطعة إما نص w:t أو فاصل افتراضي لا يُطبع */
  function paraRuns(p) {
    return [...p.getElementsByTagNameNS(W, 'r')].filter(r => closest(r, 'p') === p && !closest(r, 'del') && !closest(r, 'moveFrom'));
  }
  function paraText(p) {
    const pieces = []; let text = '';
    paraRuns(p).forEach(r => {
      for (const c of r.childNodes) {
        if (c.nodeType !== 1 || c.namespaceURI !== W) continue;
        let t = null, virt = false;
        if (c.localName === 't') t = c.textContent;
        else if (c.localName === 'tab' || c.localName === 'br' || c.localName === 'cr' || c.localName === 'footnoteReference' || c.localName === 'endnoteReference') { t = ' '; virt = true; }
        else if (c.localName === 'noBreakHyphen') { t = '-'; virt = true; }
        if (t == null || t === '') continue;
        pieces.push({ r, node: virt ? null : c, s: text.length, e: text.length + t.length }); text += t;
      }
    });
    return { text, pieces };
  }
  /* ترتيب خصائص الحرف كما يشترطه Word */
  const RPR_ORDER = ['rStyle', 'rFonts', 'b', 'bCs', 'i', 'iCs', 'caps', 'smallCaps', 'strike', 'dstrike', 'outline', 'shadow', 'emboss', 'imprint', 'noProof', 'snapToGrid', 'vanish', 'webHidden', 'color', 'spacing', 'w', 'kern', 'position', 'sz', 'szCs', 'highlight', 'u', 'effect', 'bdr', 'shd', 'fitText', 'vertAlign', 'rtl', 'cs', 'em', 'lang', 'eastAsianLayout', 'specVanish', 'oMath'];
  function setProp(rPr, local, val) {
    const d = rPr.ownerDocument;
    [...rPr.childNodes].forEach(c => { if (isW(c, local)) rPr.removeChild(c); });
    const el = d.createElementNS(W, 'w:' + local); if (val != null) el.setAttributeNS(W, 'w:val', val);
    const oi = RPR_ORDER.indexOf(local);
    const nx = [...rPr.childNodes].find(c => c.nodeType === 1 && (c.namespaceURI !== W || RPR_ORDER.indexOf(c.localName) < 0 || RPR_ORDER.indexOf(c.localName) > oi));
    rPr.insertBefore(el, nx || null);
  }
  function rPrOf(r) {
    let rp = [...r.childNodes].find(c => isW(c, 'rPr'));
    if (!rp) { rp = r.ownerDocument.createElementNS(W, 'w:rPr'); r.insertBefore(rp, r.firstChild); }
    return rp;
  }
  function mark(r, strong) {
    const rp = rPrOf(r);
    if (strong) { [...rp.childNodes].forEach(c => { if (isW(c, 'dstrike')) rp.removeChild(c); }); setProp(rp, 'strike'); setProp(rp, 'color', 'FF0000'); }
    setProp(rp, 'highlight', 'yellow');
  }
  /* يفصل كل عنصر محتوى في الرَّن إلى رَن مستقل بالخصائص نفسها */
  function atomize(r) {
    const content = [...r.childNodes].filter(c => c.nodeType === 1 && !isW(c, 'rPr'));
    if (content.length <= 1) return;
    const rp = [...r.childNodes].find(c => isW(c, 'rPr'));
    content.forEach(c => { const nr = r.cloneNode(false); if (rp) nr.appendChild(rp.cloneNode(true)); nr.appendChild(c.cloneNode(true)); r.parentNode.insertBefore(nr, r); });
    r.parentNode.removeChild(r);
  }
  function setT(tnode, s) { tnode.textContent = s; tnode.setAttributeNS(XMLNS, 'xml:space', 'preserve'); }
  /* يقسم رن نصه واحد عند حدود [a,b) ويعيد الرن الأوسط */
  function splitRun(r, tnode, a, b) {
    const T = tnode.textContent; if (a <= 0 && b >= T.length) return r;
    const mk = s => { const nr = r.cloneNode(true); const t = [...nr.childNodes].find(c => isW(c, 't')); setT(t, s); return nr; };
    const par = r.parentNode, mid = mk(T.slice(a, b));
    if (a > 0) par.insertBefore(mk(T.slice(0, a)), r);
    par.insertBefore(mid, r);
    if (b < T.length) par.insertBefore(mk(T.slice(b)), r);
    par.removeChild(r); return mid;
  }
  function markRange(p, a, b, strong) {
    let P = paraText(p);
    new Set(P.pieces.filter(x => x.e > a && x.s < b).map(x => x.r)).forEach(atomize);
    P = paraText(p);
    const hit = P.pieces.filter(x => x.e > a && x.s < b && x.node);
    for (let i = hit.length - 1; i >= 0; i--) {
      const x = hit[i], lo = Math.max(0, a - x.s), hi = Math.min(x.e - x.s, b - x.s);
      const r = splitRun(x.r, x.node, lo, hi); mark(r, strong);
    }
  }

  /* ---------- استخراج المقاطع من المستند ---------- */
  const REFS_H = /^(?:ثبت|قائمة|فهرس|فهرست)?\s*(?:ال)?(?:مصادر|مراجع)(?:\s*و\s*(?:ال)?(?:مراجع|مصادر))?$|^(?:references|bibliography|works cited|sources)$/i;
  async function docxSegments(z) {
    const parts = [['word/document.xml', 'body'], ['word/footnotes.xml', 'footnote'], ['word/endnotes.xml', 'endnote']];
    const out = { docs: {}, segs: [] }, ord = { footnote: {}, endnote: {} };
    for (const [nm, kind] of parts) {
      const xml = await z.text(nm); if (!xml) continue;
      const d = parseXml(xml); out.docs[nm] = d;
      if (kind === 'body') ['footnote', 'endnote'].forEach(k => { let n = 0; [...d.getElementsByTagNameNS(W, k + 'Reference')].forEach(r => { const id = r.getAttributeNS(W, 'id') || r.getAttribute('w:id'); if (id != null && !(id in ord[k])) ord[k][id] = ++n; }); });
      let inRefs = false, pn = 0, rn = 0;
      [...d.getElementsByTagNameNS(W, 'p')].forEach(p => {
        if (inFallback(p)) return;
        const P = paraText(p), txt = P.text;
        let where = kind, num = null;
        if (kind !== 'body') {
          const fn = closest(p, kind === 'footnote' ? 'footnote' : 'endnote'); if (!fn) return;
          const ty = fn.getAttributeNS(W, 'type') || fn.getAttribute('w:type'); if (ty && ty !== 'normal') return;
          num = fn.getAttributeNS(W, 'id') || fn.getAttribute('w:id');
        } else {
          const tt = txt.replace(/[\s:.\-–—]+$/, '').trim();
          let head = false; if (tt && tt.length < 40 && REFS_H.test(tt)) { inRefs = true; head = true; }
          else if (inRefs && /^(?:الفهارس|فهرس الموضوعات|فهرس المحتويات|الملاحق|ملحق|appendix|index)/i.test(tt)) inRefs = false;
          if (closest(p, 'tbl')) where = 'table'; else if (inRefs) where = 'refs';
          if (txt.trim()) { pn++; if (where === 'refs' && !head) rn++; }
          num = where === 'refs' ? rn : pn;
        }
        if (!txt.trim()) return;
        out.segs.push({ part: nm, p, text: txt, where, num, label: kind !== 'body' && ord[kind][num] ? ord[kind][num] : undefined });
      });
    }
    return out;
  }
  function textSegments(pages) {
    const segs = [];
    pages.forEach((pg, i) => String(pg || '').split(/\n+/).forEach((line, j) => { if (line.trim()) segs.push({ text: line, where: 'page', num: i + 1, line: j + 1 }); }));
    return segs;
  }

  /* ---------- المطابقة ---------- */
  /* يجمع عبارات المستند: كل عبارة بطول من الأطوال المطلوبة، لا تبدأ ولا تنتهي بكلمة وظيفية */
  /* يجمع عبارات المستند: كل عبارة بطول من الأطوال المطلوبة، لا تبدأ ولا تنتهي بكلمة وظيفية.
     G: Map(نص العبارة المطبّع ← مواضعها). العبارة الهيكلية (sk) تُضاف إن اختلفت عن الأصل */
  function grams(segs, lens) {
    const G = new Map(), L = [...new Set(lens)].filter(n => n >= 1 && n <= MAXN);
    const put = (k, o) => { const a = G.get(k); if (a) a.push(o); else G.set(k, [o]); };
    segs.forEach((sg, si) => {
      const T = sg.toks || (sg.toks = tokenize(sg.text));
      for (let i = 0; i < T.length; i++) {
        if (STOP.has(T[i].n)) continue;
        /* حرف أو حرفان ملتصقان بأول الاسم أو العنوان: «لمحيي الدين»، «ولكتاب» */
        const w0 = T[i].n, firsts = [[w0, 0]];
        if (/^[وفبلك]/.test(w0) && w0.length >= 4) firsts.push([tok(w0.slice(1)), 1]);
        if (/^[وف][بلك]/.test(w0) && w0.length >= 5) firsts.push([tok(w0.slice(2)), 2]);
        for (const n of L) {
          const j = i + n - 1; if (j >= T.length) continue;
          if (STOP.has(T[j].n)) continue;
          const rest = T.slice(i + 1, j + 1).map(t => t.n);
          firsts.forEach(([f0, k]) => {
            const ws = [f0].concat(rest), f = ws.join(' '), s = ws.map(skel1).join(' ');
            const o = { si, a: T[i].s + (k ? letterOff(sg.text.slice(T[i].s, T[i].e), k) : 0), b: T[j].e, n };
            put(f, o); if (s !== f) put(s, Object.assign({ sk: true }, o));
          });
        }
      }
    });
    return G;
  }
  function preLen(t, s) { let k = 1; while (/[\u064B-\u065F\u0670\u0640]/.test(t[s + k] || '')) k++; return k; }
  /* hits: [{si,a,b,tier,role,eid,src,sk}] ← يرشّح المتداخل، ويرفع المحتمل إذا اجتمع العنوان ومؤلفه في موضع واحد */
  function resolve(hits, segs) {
    hits = hits.filter(h => h.tier !== 'q' || !h.sk);
    const bySeg = new Map();
    hits.forEach(h => { (bySeg.get(h.si) || bySeg.set(h.si, []).get(h.si)).push(h); });
    const out = [];
    bySeg.forEach((H, si) => {
      const eidsT = new Set(H.filter(h => h.role === 't').map(h => h.eid)), eidsA = new Set(H.filter(h => h.role === 'a').map(h => h.eid));
      const sgt = segs[si].text;
      const sg0 = segs[si], citeSeg = CITE_W.has(sg0.where);
      /* قرائن الإحالة حول العنوان: قبله («انظر»، «كتابه»)، وبعده («ص ٢٠»، «٣/١٢»، الطبعة، الناشر)، وحدّاه: هل يقوم العنوان بنفسه بين علامات الترقيم أم هو عبارة في درج الجملة */
      const cueOf = h => {
        const pre = sgt.slice(Math.max(0, h.a - 30), h.a).replace(DIAC, '').replace(/(^|\s)(?:في|من|على|علي|عن|إلى|الى)\s*$/, '$1'), post = sgt.slice(h.b, h.b + 30).replace(DIAC, '');
        /* «كتاب الجهاد، باب …» في تخريج الحديث كتابٌ من أبواب المصنَّف، لا عنوان مستقل */
        const hd = /(?:رواه|أخرجه|اخرجه|خرجه|صحيح|سنن|مسند|موطأ|الموطأ|مصنف|البخاري|مسلم|الترمذي|النسائي|داود|ماجه|أحمد|احمد|الحاكم|البيهقي)[^.؛]{0,25}$/.test(pre) || /^\s*[،,]?\s*(?:باب|ح\s*[(\d٠-٩]|حديث\s*رقم|رقم)/.test(post);
        if (hd) return { b: false, a: false, q: false, L: false, R: false };
        return { b: CUE_B.test(pre), a: CUE_A.test(post), q: /[«"“(]\s*$/.test(pre) && /^\s*[»"”)]/.test(post),
          L: /(?:^|[،,.:؛\-–—(«"“*•]|\n)\s*$/.test(pre) || CUE_B.test(pre), R: /^\s*(?:$|[،,.:؛)»"”\-–—(\[]|ل\S|لل|تأليف|تصنيف|بقلم)/.test(post) || CUE_A.test(post) };
      };
      /* الدقة أولًا: العنوان يُعلَّم إذا اقترن باسم مؤلفه في الفقرة نفسها، أو قام بنفسه في موضع إحالة.
         أما العبارة الشائعة («رسول الله»، «لا إله إلا الله»، «أسماء الله وصفاته») فلا تُعلَّم وحدها في أي موضع */
      H.forEach(h => {
        if (h.role !== 't') return;
        if (!h.sk && eidsA.has(h.eid)) { h.pair = true; h.tier = 'c'; return; }
        if (h.tier === 'q') return;
        const txt = sgt.slice(h.a, h.b), nW = words(txt).length, c = cueOf(h);
        if (isGeneric(txt)) { h.tier = h.tier === 'c' && !h.sk && nW >= 3 && c.b && c.a ? 'p' : 'q'; return; }
        const strong = c.q || (c.b && (c.R || nW >= 3)) || (c.L && c.a) || (sg0.where === 'refs' && c.L && c.R) || (citeSeg && c.L && c.R && nW >= 4);
        if (strong) { if (h.sk) h.tier = 'p'; return; }
        h.tier = c.L && c.R && nW >= 4 && !h.sk ? 'p' : 'q';
      });
      H.forEach(h => { if (h.role === 'a' && (h.tier === 'p' || h.tier === 'q') && !h.sk && eidsT.has(h.eid) && H.some(t => t.role === 't' && t.eid === h.eid && t.tier !== 'q')) { h.tier = 'c'; h.pair = true; } });
      for (let q = H.length - 1; q >= 0; q--) if (H[q].tier === 'q') H.splice(q, 1);   /* عنوان قصير لم يقترن بمؤلفه */
      /* اسم في وسط سلسلة نسب («أحمد بن محمد بن ناصر») لا يُعدّ مؤكدًا */
      H.forEach(h => { if (h.role === 'a' && h.tier === 'c' && !h.pair && /(^|\s)(ا?بن|بنت)\s*$/.test(base(sgt.slice(Math.max(0, h.a - 8), h.a)))) h.tier = 'p'; });
      H.sort((x, y) => (y.b - y.a) - (x.b - x.a) || (x.tier === 'c' ? -1 : 1));
      const kept = [];
      H.forEach(h => {
        const ov = kept.find(k => h.a < k.b && k.a < h.b);
        if (!ov) { kept.push(h); return; }
        if (h.tier === 'c' && ov.tier === 'p') { for (let q = kept.length - 1; q >= 0; q--) if (kept[q].tier === 'p' && h.a < kept[q].b && kept[q].a < h.b) kept.splice(q, 1); if (!kept.some(k => h.a < k.b && k.a < h.b)) kept.push(h); }
      });
      kept.sort((x, y) => x.a - y.a).forEach(h => { const sg = segs[si]; h.text = sg.text.slice(h.a, h.b); h.ctx = ctxOf(sg.text, h.a, h.b); out.push(h); });
    });
    return out.sort((x, y) => x.si - y.si || x.a - y.a).map((h, i) => Object.assign(h, { id: i + 1 }));
  }
  function ctxOf(t, a, b) {
    const L = Math.max(0, a - 70), R = Math.min(t.length, b + 70);
    return { pre: (L > 0 ? '…' : '') + t.slice(L, a), hit: t.slice(a, b), post: t.slice(b, R) + (R < t.length ? '…' : '') };
  }
  function matchLocal(G, idx) {
    const hits = [];
    G.forEach((occ, key) => { const E = idx.M.get(key); if (!E) return; occ.forEach(o => E.forEach(e => hits.push({ si: o.si, a: o.a, b: o.b, tier: o.sk && e.tier !== 'q' ? 'p' : e.tier, role: e.role, eid: e.eid, src: 'user', sk: !!(o.sk || e.sk), label: e.label }))); });
    return hits;
  }
  /* الخادم: query(hashesString, chunkIndex) → { m: [[index, [[id, role, tier]...]]...], over }
     تُخلط العبارات قبل الإرسال فلا يُعرف ترتيبها في المستند. الصفة بحرف كبير: مفتاح تهجئة مقاربة */
  const MAX_CHUNK = 100000, MAX_CHUNKS = 12;
  async function matchRemote(G, query, onProgress) {
    const keys = [...G.keys()];
    if (keys.length > MAX_CHUNK * MAX_CHUNKS) throw new Error('toolong');
    for (let i = keys.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [keys[i], keys[j]] = [keys[j], keys[i]]; }
    const hs = keys.map(k => h48('mrj1|' + k)), hits = []; let over = false;
    for (let i = 0, c = 0; i < hs.length; i += MAX_CHUNK, c++) {
      const res = await query(hs.slice(i, i + MAX_CHUNK).join(''), c);
      if (res && res.over) over = true;
      ((res && res.m) || []).forEach(([ix, E]) => {
        const key = keys[i + ix]; if (!key) return;
        E.forEach(([eid, role, tier]) => { const ksk = role === 'T' || role === 'A', r = String(role).toLowerCase(); G.get(key).forEach(o => hits.push({ si: o.si, a: o.a, b: o.b, tier: o.sk && tier !== 'q' ? 'p' : tier, role: r, eid: 'd' + eid, src: 'default', sk: !!(o.sk || ksk) })); });
      });
      onProgress && onProgress(Math.min(1, (i + MAX_CHUNK) / hs.length));
    }
    return { hits, over, sent: hs.length };
  }

  /* ---------- النسخة المعلَّمة ---------- */
  async function annotateDocx(z, model, hits) {
    const byP = new Map();
    hits.filter(h => h.decision !== 'no').forEach(h => { const sg = model.segs[h.si]; (byP.get(sg.p) || byP.set(sg.p, []).get(sg.p)).push(h); });
    byP.forEach((H, p) => { H.sort((x, y) => y.a - x.a).forEach(h => markRange(p, h.a, h.b, h.tier === 'c' || h.decision === 'yes')); });
    const rep = new Map(), te = new TextEncoder();
    Object.entries(model.docs).forEach(([nm, d]) => { if ([...byP.keys()].some(p => p.ownerDocument === d)) rep.set(nm, te.encode(serialize(d))); });
    return Zip.write(z, rep);
  }

  /* ---------- جدول المواضع: ملف Word أبيض بلا أي شعار ---------- */
  const xe = s => String(s == null ? '' : s).replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  async function tableDocx(title, sub, cols, rows, widths) {
    const run = (t, o = {}) => `<w:r><w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:cs="Arial"/>${o.b ? '<w:b/><w:bCs/>' : ''}${o.color ? `<w:color w:val="${o.color}"/>` : ''}<w:sz w:val="${o.sz || 22}"/><w:szCs w:val="${o.sz || 22}"/>${o.hl ? '<w:highlight w:val="yellow"/>' : ''}<w:rtl/></w:rPr><w:t xml:space="preserve">${xe(t)}</w:t></w:r>`;
    const par = (inner, o = {}) => `<w:p><w:pPr><w:bidi/><w:spacing w:before="${o.before || 0}" w:after="${o.after == null ? 60 : o.after}"/>${o.jc ? `<w:jc w:val="${o.jc}"/>` : ''}</w:pPr>${inner}</w:p>`;
    const tw = widths.reduce((a, b) => a + b, 0);
    const cell = (inner, w, shade) => `<w:tc><w:tcPr><w:tcW w:w="${w}" w:type="dxa"/>${shade ? `<w:shd w:val="clear" w:color="auto" w:fill="${shade}"/>` : ''}</w:tcPr>${inner}</w:tc>`;
    const hdr = `<w:tr><w:trPr><w:tblHeader/></w:trPr>${cols.map((c, i) => cell(par(run(c, { b: true, sz: 20 }), { after: 0 }), widths[i], 'EDEDED')).join('')}</w:tr>`;
    const body = rows.map(r => `<w:tr><w:trPr><w:cantSplit/></w:trPr>${r.map((c, i) => cell(Array.isArray(c) ? par(c.map(x => typeof x === 'string' ? run(x, { sz: 20 }) : run(x.t, Object.assign({ sz: 20 }, x))).join(''), { after: 0 }) : par(run(c, { sz: 20 }), { after: 0 }), widths[i])).join('')}</w:tr>`).join('');
    const bd = 'w:val="single" w:sz="4" w:space="0" w:color="999999"';
    const docXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n<w:document xmlns:w="${W}"><w:body>${par(run(title, { b: true, sz: 30 }), { after: 80 })}${sub.map(s => par(run(s, { sz: 20, color: '555555' }), { after: 40 })).join('')}${par('', { after: 120 })}<w:tbl><w:tblPr><w:bidiVisual/><w:tblW w:w="${tw}" w:type="dxa"/><w:tblBorders><w:top ${bd}/><w:left ${bd}/><w:bottom ${bd}/><w:right ${bd}/><w:insideH ${bd}/><w:insideV ${bd}/></w:tblBorders><w:tblLayout w:type="fixed"/><w:tblCellMar><w:top w:w="60" w:type="dxa"/><w:left w:w="80" w:type="dxa"/><w:bottom w:w="60" w:type="dxa"/><w:right w:w="80" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>${widths.map(w => `<w:gridCol w:w="${w}"/>`).join('')}</w:tblGrid>${hdr}${body}</w:tbl>${par('')}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="567" w:footer="567" w:gutter="0"/><w:bidi/></w:sectPr></w:body></w:document>`;
    const ct = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>`;
    const rels = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>`;
    const te = new TextEncoder();
    return Zip.write(null, null, [['[Content_Types].xml', te.encode(ct)], ['_rels/.rels', te.encode(rels)], ['word/document.xml', te.encode(docXml)]]);
  }

  /* ---------- قراءة المستند المفحوص ---------- */
  async function readTarget(file, pdfText) {
    const buf = await file.arrayBuffer(), name = file.name || '';
    if (buf.byteLength > LIMIT.file) throw new Error('toolarge');
    if (/\.docx$/i.test(name) || (isZip(buf) && !/\.odt$/i.test(name))) {
      const z = await Zip.read(buf); if (!z.has('word/document.xml')) throw new Error('docx');
      const m = await docxSegments(z); return { kind: 'docx', z, model: m, segs: m.segs };
    }
    if (/\.odt$/i.test(name)) {
      const z = await Zip.read(buf), xml = await z.text('content.xml'); if (!xml) throw new Error('odt');
      const d = parseXml(xml), segs = [];
      const TN = 'urn:oasis:names:tc:opendocument:xmlns:text:1.0';
      /* بترتيب المستند، دون نصوص الحواشي داخل الفقرة، ومع المسافات والجدولة وفواصل الأسطر */
      const txt = el => { let o = ''; el.childNodes.forEach(c => { if (c.nodeType === 3) o += c.nodeValue; else if (c.nodeType === 1) { if (c.namespaceURI === TN && (c.localName === 'note' || c.localName === 'note-body')) return; if (c.namespaceURI === TN && (c.localName === 'tab' || c.localName === 'line-break')) o += ' '; else if (c.namespaceURI === TN && c.localName === 's') o += ' '.repeat(Math.max(1, Number(c.getAttributeNS(TN, 'c')) || 1)); else o += txt(c); } }); return o; };
      let n = 0, fn = 0; const walk = el => el.childNodes.forEach(c => { if (c.nodeType !== 1) return; if (c.namespaceURI === TN && (c.localName === 'p' || c.localName === 'h')) { const t = txt(c); if (t.trim()) segs.push({ text: t, where: 'para', num: ++n }); [...c.getElementsByTagNameNS(TN, 'note-body')].forEach(nb => { const t2 = nb.textContent; fn++; if (t2.trim()) segs.push({ text: t2, where: 'footnote', num: fn }); }); } else walk(c); });
      walk(d.documentElement);
      return { kind: 'text', segs };
    }
    if (/\.pdf$/i.test(name) || file.type === 'application/pdf') {
      if (!pdfText) throw new Error('pdf'); const pages = await pdfText(buf); return { kind: 'pdf', segs: textSegments(pages), pages: pages.length };
    }
    if (/\.doc$/i.test(name)) throw new Error('doc');
    if (/\.(txt|md|text|csv)$/i.test(name) || /^text\//.test(file.type)) {
      const t = new TextDecoder().decode(buf); let n = 0; return { kind: 'text', segs: t.split(/\r?\n/).filter(l => l.trim()).map(l => ({ text: l, where: 'para', num: ++n })) };
    }
    throw new Error('format');
  }

  const API = { VERSION, base, tok, tokenize, skel1, words, isGeneric, splitAuthors, entryKeys, h48, hashKey, serverRows, localIndex, readList, parseManual, splitEntry, dedupeEntries, Zip, crc32, parseXml, serialize, paraText, markRange, docxSegments, textSegments, grams, resolve, matchLocal, matchRemote, annotateDocx, tableDocx, readTarget, W };
  if (typeof module !== 'undefined' && module.exports) module.exports = API; else root.MRJ = API;
})(typeof self !== 'undefined' ? self : this);
