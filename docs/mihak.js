/* مِحَكّ | المدقّق العلمي — محرك مطابقة النقول العربية
   يعمل على الجهاز وحده، بلا شبكة. لا يعدّل نص الباحث، ولا يحكم إلا بعد مقابلة فعلية للنص بمصدره.
   الواجهة: MIHAK.check(quote, docs, opts) → نتيجة فيها الرموز V01–V17 والفروق كلمةً كلمة والدليل. */
(function (root) {
  'use strict';
  const VERSION = 'mihak-1.0';

  /* ---------- التطبيع: نسختان لكل كلمة، والأصل محفوظ ---------- */
  const DIAC = /[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06DC\u06DF-\u06E8\u06EA-\u06ED\u08D3-\u08FF]/g;
  const DIG = { '٠': '0', '١': '1', '٢': '2', '٣': '3', '٤': '4', '٥': '5', '٦': '6', '٧': '7', '٨': '8', '٩': '9', '۰': '0', '۱': '1', '۲': '2', '۳': '3', '۴': '4', '۵': '5', '۶': '6', '۷': '7', '۸': '8', '۹': '9' };
  const LIG = [[/صلى الله عليه (وآله )?وسلم/g, 'ﷺ'], [/عز وجل/g, '﷿'], [/رضي الله عنه/g, '﵁'], [/رضي الله عنها/g, '﵂'], [/رحمه الله/g, '﵀'], [/جل جلاله/g, 'ﷻ'], [/سبحانه وتعالى/g, 'سبحانه']];
  function light(w) { // يزيل الحركات والتطويل والترقيم فقط
    return String(w).replace(DIAC, '').replace(/\u0640/g, '').replace(/[٠-٩۰-۹]/g, d => DIG[d]).replace(/[^\u0621-\u064A\u0671-\u06D3\uFDF0-\uFDFF\uFE70-\uFEFF\u0600-\u0603\w﷽ﷺ﷿﵁﵂﵀ﷻ]/g, '');
  }
  function heavy(w) { // يوحّد صور الهمزات والألف المقصورة والتاء المربوطة
    return light(w).replace(/[أإآٱ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه').replace(/ؤ/g, 'و').replace(/ئ/g, 'ي').replace(/ء/g, '');
  }
  const FN = /\(\s*¬?\s*[0-9٠-٩]{1,3}\s*\)|\[\s*[0-9٠-٩]{1,3}\s*\]|¬\s*[0-9٠-٩]{1,3}|[¹²³⁴⁵⁶⁷⁸⁹⁰]+/g;
  function prep(text) { // نص خام → كلمات: [{r: الأصل, l: خفيف, h: ثقيل, i: موضعه في النص}]
    let t = String(text || '').replace(FN, ' ');
    LIG.forEach(([a, b]) => { t = t.replace(a, b); });
    const out = []; const re = /\S+/g; let m, br = false;
    while ((m = re.exec(t))) { const r = m[0]; const open = r.includes('['), close = r.includes(']'); if (open) br = true; const l = light(r); if (l) out.push({ r, l, h: heavy(r), i: m.index, br }); if (close) br = false; }
    return out;
  }
  const ELL = /(?:\.\s*){3,}|…|\(\s*(?:\.\s*){2,}\)|\[\s*(?:\.\s*){2,}\]/;
  function segments(quote) { return String(quote || '').split(new RegExp(ELL.source, 'g')).map(s => s.trim()).filter(s => prep(s).length); }

  /* ---------- الكلمات ذات الحساسية الدلالية ---------- */
  const SENS = {
    'لا': 'أداة نفي', 'لم': 'أداة نفي', 'لن': 'أداة نفي', 'ليس': 'أداة نفي', 'ليست': 'أداة نفي', 'ما': 'أداة نفي أو موصول', 'غير': 'نفي أو استثناء', 'دون': 'نفي أو تقييد',
    'الا': 'استثناء', 'سوي': 'استثناء', 'عدا': 'استثناء', 'خلا': 'استثناء', 'لكن': 'استدراك', 'بل': 'إضراب',
    'كل': 'سور كلي', 'جميع': 'سور كلي', 'بعض': 'سور جزئي', 'اكثر': 'تقييد بالأكثر', 'عامه': 'تقييد', 'انما': 'حصر', 'فقط': 'حصر',
    'يجوز': 'حكم', 'لايجوز': 'حكم', 'يجب': 'حكم', 'واجب': 'حكم', 'يحرم': 'حكم', 'حرام': 'حكم', 'يكره': 'حكم', 'يستحب': 'حكم', 'يمتنع': 'حكم', 'يصح': 'حكم', 'يبطل': 'حكم',
    'بالضروره': 'جزم', 'قطعا': 'جزم', 'غالبا': 'تقييد بالغالب', 'مطلقا': 'إطلاق', 'ابدا': 'تأبيد', 'قد': 'تقليل أو تحقيق', 'ربما': 'احتمال', 'لعل': 'احتمال',
    'بشرط': 'شرط', 'ان': 'شرط أو توكيد', 'اذا': 'شرط', 'لو': 'شرط', 'لولا': 'شرط',
    'قيل': 'حكاية قول', 'زعم': 'حكاية قول', 'زعموا': 'حكاية قول', 'حكي': 'حكاية قول', 'يقال': 'حكاية قول', 'قالوا': 'حكاية قول',
    'الصحيح': 'ترجيح', 'الراجح': 'ترجيح', 'الاصح': 'ترجيح', 'المختار': 'ترجيح', 'الصواب': 'ترجيح', 'الاظهر': 'ترجيح', 'باطل': 'رد'
  };
  function core(h) { // يجرّد حروف العطف والجر المتصلة: والصحيح → الصحيح، فلا → لا، بالضرورة → بالضروره
    if (SENS[h]) return h;
    for (const p of ['وال', 'فال', 'و', 'ف']) if (h.startsWith(p) && h.length > p.length + 1) { const c = (p.endsWith('ال') ? 'ال' : '') + h.slice(p.length); if (SENS[c]) return c; }
    if (h.startsWith('ول') || h.startsWith('فل')) { const c = h.slice(1); if (SENS[c]) return c; }
    return h;
  }
  const STRONG = new Set(['لا', 'لم', 'لن', 'ليس', 'ليست', 'غير', 'دون', 'الا', 'سوي', 'عدا', 'خلا', 'لكن', 'بل', 'بشرط', 'ما']);
  const strongOf = (w, edge) => { if (!w) return ''; const c = core(w.h); return STRONG.has(c) && (edge === 'start' || c !== 'ما') ? SENS[c] : ''; };
  const sensOf = w => { if (!w) return ''; const c = core(w.h); return SENS[c] || ''; };

  /* ---------- مسافة لفنشتاين بين كلمتين ---------- */
  function lev(a, b) {
    if (a === b) return 0; const m = a.length, n = b.length; if (!m) return n; if (!n) return m;
    let p = new Array(n + 1), c = new Array(n + 1); for (let j = 0; j <= n; j++) p[j] = j;
    for (let i = 1; i <= m; i++) { c[0] = i; for (let j = 1; j <= n; j++) c[j] = Math.min(p[j] + 1, c[j - 1] + 1, p[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1)); [p, c] = [c, p]; }
    return p[n];
  }
  const noAl = w => w.length > 4 && w.startsWith('ال') ? w.slice(2) : w;
  const near = (a, b) => { if (noAl(a) === noAl(b)) return true; const d = lev(a, b), L = Math.max(a.length, b.length); return L >= 3 && d <= Math.max(1, Math.floor(L * .25)); };

  /* ---------- المحاذاة: محاذاة شبه شاملة لكلمات النقل على نافذة من المصدر ---------- */
  function align(Q, S) {
    const n = Q.length, m = S.length, M = 3, V = 1, X = -2, G = -2;
    const H = [], B = [];
    for (let i = 0; i <= n; i++) { H.push(new Float32Array(m + 1)); B.push(new Uint8Array(m + 1)); }
    for (let i = 1; i <= n; i++) { H[i][0] = i * G; B[i][0] = 2; }
    for (let j = 1; j <= m; j++) { H[0][j] = 0; B[0][j] = 3; } // بداية حرة في المصدر
    for (let i = 1; i <= n; i++) for (let j = 1; j <= m; j++) {
      const q = Q[i - 1], s = S[j - 1], eq = q.h === s.h, nr = !eq && near(q.h, s.h);
      const d = H[i - 1][j - 1] + (eq ? M : nr ? V : X), u = H[i - 1][j] + G, l = H[i][j - 1] + (i === n ? 0 : G);
      if (d >= u && d >= l) { H[i][j] = d; B[i][j] = 1; } else if (u >= l) { H[i][j] = u; B[i][j] = 2; } else { H[i][j] = l; B[i][j] = 3; }
    }
    let j = 0, best = -1e9; for (let k = 0; k <= m; k++) if (H[n][k] > best) { best = H[n][k]; j = k; }
    const ops = []; let i = n, end = j;
    while (i > 0) {
      const b = B[i][j];
      if (b === 1) { const q = Q[i - 1], s = S[j - 1]; ops.push({ t: q.h === s.h ? (q.l === s.l ? 'eq' : 'form') : near(q.h, s.h) ? 'var' : 'sub', q, s, si: j - 1 }); i--; j--; }
      else if (b === 2) { ops.push({ t: 'ins', q: Q[i - 1] }); i--; }
      else { ops.push({ t: 'del', s: S[j - 1], si: j - 1 }); j--; }
    }
    ops.reverse();
    while (ops.length && ops[0].t === 'del') ops.shift();
    let start = ops.length ? (ops.find(o => o.si != null) || {}).si : j; if (start == null) start = j;
    return { ops, score: best, start, end: end - 1 };
  }

  /* ---------- اختيار المواضع المرشحة بالمرساة ---------- */
  function candidates(Q, S, K) {
    const pos = new Map(); S.forEach((w, k) => { const a = pos.get(w.h); if (a) a.push(k); else pos.set(w.h, [k]); });
    const hit = new Map(); const n = Q.length;
    Q.forEach((q, qi) => { const a = pos.get(q.h); if (!a || a.length > 400) return; a.forEach(k => { const st = Math.max(0, k - qi); const b = Math.floor(st / Math.max(4, Math.floor(n / 2))); hit.set(b, (hit.get(b) || 0) + 1); }); });
    const bucket = Math.max(4, Math.floor(n / 2));
    return [...hit.entries()].sort((a, b) => b[1] - a[1]).slice(0, K || 6).map(([b]) => Math.max(0, b * bucket - n)).filter((v, i, a) => a.indexOf(v) === i);
  }

  /* ---------- الوثائق: صفحات متتابعة لكل كتاب، المتن والحاشية منفصلان ---------- */
  function flatten(doc) {
    if (doc._flat) return doc._flat;
    const W = []; const marks = [];
    (doc.pages || []).forEach((p, pi) => { prep(p.text || '').forEach(w => { w.pi = pi; w.fn = false; W.push(w); }); marks.push(W.length); });
    (doc.pages || []).forEach((p, pi) => { prep(p.foot || '').forEach(w => { w.pi = pi; w.fn = true; W.push(w); }); });
    doc._flat = W; return W;
  }
  const locText = p => p ? ((p.part ? 'ج' + p.part + '/' : '') + (p.page != null && p.page !== '' ? 'ص' + p.page : '')) : '';
  function parseLoc(s) { // «ج2/ص45» «2/45» «ص 57» «(٣/١٢٤)» → {part, page}
    const t = String(s || '').replace(/[٠-٩]/g, d => DIG[d]);
    let m = t.match(/ج\s*\.?\s*(\d+)\D{0,6}?ص\s*\.?\s*:?\s*(\d+)/); if (m) return { part: +m[1], page: +m[2] };
    m = t.match(/(\d+)\s*[\/\\]\s*(\d+)/); if (m) return { part: +m[1], page: +m[2] };
    m = t.match(/ص\s*\.?\s*:?\s*(\d+)/); if (m) return { part: null, page: +m[1] };
    m = t.match(/^\s*\(?(\d+)\)?\s*$/); if (m) return { part: null, page: +m[1] };
    return null;
  }

  /* ---------- قرائن السياق ---------- */
  const REPORT = ['قيل', 'فان قيل', 'فان قال', 'وان قال', 'اذا قال', 'فاذا قال', 'ان قال', 'فان قالوا', 'وان قالوا', 'قالت طائفه', 'طائفه', 'ذهبت طائفه', 'قال قوم', 'قالوا', 'زعم', 'زعموا', 'حكي', 'يقال', 'ذهب قوم', 'ذهب بعضهم', 'قال بعضهم', 'وقال قوم', 'قال المخالف', 'وزعم', 'حكاه', 'يرون', 'قول من قال', 'شبهه', 'شبهتهم', 'احتجوا', 'استدلوا'];
  const CONT = ['الا', 'لكن', 'لكنه', 'غير ان', 'بيد ان', 'بشرط', 'الا ان', 'الا اذا', 'والصحيح', 'والراجح', 'والصواب', 'والجواب', 'قلنا', 'قلت', 'وهذا باطل', 'وليس كذلك', 'وفيه نظر', 'وهو مردود', 'وهذا غلط', 'وهذا خطا', 'بل', 'والحق'];
  const strip1 = h => h.length > 3 && /^[وف]/.test(h) ? h.slice(1) : h;
  const hasPhrase = (words, list, fromStart) => {
    const a = ' ' + words.map(w => w.h).join(' ') + ' ', b = ' ' + words.map(w => strip1(w.h)).join(' ') + ' ';
    return list.find(p => fromStart ? [a, b].some(s => s.startsWith(' ' + p + ' ') || s.startsWith(' و' + p + ' ') || s.startsWith(' ف' + p + ' ')) : a.includes(' ' + p + ' ') || b.includes(' ' + p + ' ')) || '';
  };
  const lastAt = (words, list) => { let k = -1; words.forEach((w, i) => { const h = strip1(w.h); if (list.some(p => p.split(' ').length === 1 ? (h === p || w.h === p) : false)) k = i; }); for (const p of list.filter(p => p.includes(' '))) { const ps = p.split(' '); for (let i = 0; i + ps.length <= words.length; i++) if (ps.every((x, j) => strip1(words[i + j].h) === x || words[i + j].h === x)) k = Math.max(k, i + ps.length - 1); } return k; };
  const HV = L => L.map(p => p.split(' ').map(heavy).join(' '));
  REPORT.splice(0, REPORT.length, ...HV(REPORT)); CONT.splice(0, CONT.length, ...HV(CONT));
  const OWN = ['قيل له', 'قيل لك', 'قيل لهم', 'يقال له', 'يقال لهم', 'ان يقال', 'قال له', 'فيقال', 'قلنا', 'قلت', 'الصحيح', 'الراجح', 'الصواب', 'والجواب', 'الجواب', 'باطل', 'والحق', 'الحق'];
  OWN.splice(0, OWN.length, ...HV(OWN));
  const SOFTP = /[.:؛!؟،,]["»”)\]]*$/;
  const ENDP = /[.:؛!؟]["»”)\]]*$/;

  /* ---------- الفحص ---------- */
  function checkIn(doc, segs, opt) {
    const S = flatten(doc); if (!S.length) return null;
    const parts = []; let from = 0;
    for (const Qs of segs) {
      const Q = prep(Qs); if (!Q.length) continue;
      const sub = from ? S.slice(from) : S;
      const cs = candidates(Q, sub, 6); let best = null;
      for (const c of cs.length ? cs : [0]) {
        const lo = c, hi = Math.min(sub.length, c + Q.length * 2 + 12);
        const win = sub.slice(lo, hi); if (!win.length) continue;
        const a = align(Q, win); a.score -= a.ops.filter(o => o.s && o.s.br).length * .5; a.start += lo + from; a.end += lo + from; a.ops.forEach(o => { if (o.si != null) o.si += lo + from; });
        if (!best || a.score > best.score) best = a;
      }
      if (!best) return null;
      best.Q = Q; parts.push(best); from = Math.max(from, best.end + 1);
    }
    if (!parts.length) return null;
    const ops = parts.flatMap((p, k) => k ? [{ t: 'gap' }].concat(p.ops) : p.ops);
    const nq = parts.reduce((a, p) => a + p.Q.length, 0);
    const good = ops.filter(o => o.t === 'eq' || o.t === 'form' || o.t === 'var').length;
    const sim = nq ? good / nq : 0;
    const start = parts[0].start, end = parts[parts.length - 1].end;
    return { doc, ops, parts, sim, start, end, nq, score: parts.reduce((a, p) => a + p.score, 0) };
  }

  const STOP = new Set(['في', 'من', 'علي', 'الي', 'عن', 'ان', 'او', 'ثم', 'هذا', 'هذه', 'ذلك', 'التي', 'الذي', 'هو', 'هي', 'ما', 'مع', 'كان', 'قد', 'له', 'به', 'كما']);
  const stem = h => { let w = h.replace(/^(وال|فال|بال|كال|لل|ال|و|ف|ب|ل|ك)(?=...)/, ''); w = w.replace(/(هما|كما|هم|هن|ها|كم|نا|ته|ه|ك|ي|ون|ين|ات|وا)$/, m => w.length - m.length >= 3 ? '' : m); return w.slice(0, 4); };
  function gist(quote, pool) {
    const Q = prep(quote).filter(w => !STOP.has(w.h)).map(w => stem(w.h)); if (Q.length < 3) return null; const qs = new Set(Q); let best = null;
    for (const d of pool) { const S = flatten(d).filter(w => !w.fn), L = Math.max(Q.length * 2, 12);
      for (let i = 0; i < S.length; i += Math.max(2, Math.floor(L / 4))) { const win = S.slice(i, i + L), hit = new Set(); win.forEach(w => { const s = stem(w.h); if (qs.has(s)) hit.add(s); }); const ov = hit.size / qs.size; if (!best || ov > best.ov) best = { ov, d, i, L }; } }
    if (!best || best.ov < .4) return null; const S = flatten(best.d).filter(w => !w.fn), win = S.slice(best.i, best.i + best.L), p = best.d.pages[win[0].pi] || {};
    return { ov: best.ov, found: { doc: best.d.id, title: best.d.title || '', edition: best.d.edition || '', part: p.part, page: p.page, loc: locText(p), inFoot: false, exact: win.map(w => w.r).join(' '), before: '', after: '' } };
  }
  function check(quote, docs, opt) {
    opt = opt || {};
    const res = { engine: VERSION, at: Date.now(), codes: [], notes: [], ops: [], sim: 0, found: null, cands: [] };
    const segs = segments(quote);
    if (!prep(quote).length) { res.codes.push('V16'); res.notes.push('النقل فارغ'); return res; }
    const pool = (docs || []).filter(d => d && d.pages && d.pages.length);
    if (!pool.length) { res.codes.push('V13'); res.notes.push('لم يُرفع نص هذا المصدر بعد، فلا حكم على الإحالة: الفحص معلّق حتى يتوفر النص'); return res; }
    const tries = pool.map(d => checkIn(d, segs, opt)).filter(Boolean).sort((a, b) => b.sim - a.sim || b.score - a.score);
    res.cands = tries.slice(0, 4).map(t => ({ doc: t.doc.id, sim: Math.round(t.sim * 100) }));
    const runOf = t => { let b = 0, c = 0; t.ops.forEach(o => { if (o.t === 'eq' || o.t === 'form') { c++; b = Math.max(b, c); } else if (o.t !== 'gap') c = 0; }); return b; };
    const runV = t => { let b = 0, c = 0; t.ops.forEach(o => { if (o.t === 'eq' || o.t === 'form' || o.t === 'var') { c++; b = Math.max(b, c); } else if (o.t !== 'gap') c = 0; }); return b; };
    tries.forEach(t => { t.run = runOf(t); const exactN = t.ops.filter(o => o.t === 'eq' || o.t === 'form').length; t.ok = t.sim >= .6 && (t.run >= Math.min(3, t.nq) || (runV(t) >= Math.min(4, t.nq) && exactN >= 2)); });
    let T = tries.find(t => t.ok) || null;
    if (!T && opt.mode === 'meaning') { const g = gist(quote, pool); if (g) { res.codes.push('V12'); res.sim = g.ov; res.found = g.found; res.notes.push('النقل بالمعنى: أقرب موضع يشترك معه في ' + Math.round(g.ov * 100) + '٪ من ألفاظه الأصلية. الحكم على سلامة الفهم للباحث والمشرف، لا للآلة'); return res; } }
    if (!T) { const c0 = tries[0]; if (c0 && c0.sim >= .35) { const S0 = flatten(c0.doc), w0 = S0[c0.start] || {}, p0 = c0.doc.pages[w0.pi] || {}; res.closest = { doc: c0.doc.id, loc: locText(p0), text: S0.slice(c0.start, c0.end + 1).map(w => w.r).join(' '), sim: Math.round(c0.sim * 100) }; } }
    if (!T) { res.codes.push('V14'); res.sim = tries[0] ? tries[0].sim : 0; res.notes.push('لم يُعثر على النص في ' + (pool.length > 1 ? 'النصوص المتاحة لهذا المصدر' : 'نص المصدر المتاح') + '. عدم العثور لا يثبت عدم الوجود: وسّع البحث في طبعة أخرى أو صفحات أخرى'); return res; }
    const S = flatten(T.doc), W0 = S[T.start] || {}, W1 = S[T.end] || W0;
    const pg = T.doc.pages[W0.pi] || {}, pgEnd = T.doc.pages[W1.pi] || pg;
    const exact = S.slice(T.start, T.end + 1).map(w => w.r).join(' ');
    const before = S.slice(Math.max(0, T.start - 30), T.start).filter(w => w.pi === W0.pi && w.fn === W0.fn);
    const after = S.slice(T.end + 1, T.end + 25).filter(w => w.fn === W1.fn);
    res.sim = T.sim; res.ops = T.ops.map(o => ({ t: o.t, q: o.q ? o.q.r : '', s: o.s ? o.s.r : '', sens: o.t === 'eq' || o.t === 'form' || o.t === 'gap' ? '' : sensOf(o.q || o.s) || (o.s ? sensOf(o.s) : '') }));
    res.found = { doc: T.doc.id, title: T.doc.title || '', edition: T.doc.edition || '', part: pg.part != null ? pg.part : null, page: pg.page != null ? pg.page : null, pageEnd: pgEnd !== pg ? pgEnd.page : null, loc: locText(pg) + (pgEnd !== pg ? '–' + pgEnd.page : ''), inFoot: !!W0.fn, exact, before: before.map(w => w.r).join(' '), after: after.map(w => w.r).join(' ') };
    // الرموز
    const C = res.codes, ops = T.ops, has = t => ops.some(o => o.t === t);
    const dels = ops.filter(o => o.t === 'del'), ins = ops.filter(o => o.t === 'ins'), subs = ops.filter(o => o.t === 'sub'), vars = ops.filter(o => o.t === 'var'), forms = ops.filter(o => o.t === 'form');
    const meaning = opt.mode === 'meaning';
    if (meaning) {
      if (T.sim >= .9 && !dels.length && !ins.length && !subs.length) C.push(forms.length || vars.length ? 'V02' : 'V01'); else C.push('V12');
    } else if (!dels.length && !ins.length && !subs.length && !vars.length) C.push(forms.length ? 'V02' : 'V01');
    else {
      if (vars.length && vars.length >= Math.max(2, T.nq * .3) && !dels.length && !ins.length) C.push('V17');
      if ((subs.length || vars.length) && !C.includes('V17')) C.push('V05');
      if (dels.length) C.push('V06');
      if (ins.length) C.push('V07');
      if (T.sim < .6) C.push('V12');
    }
    const sensOps = res.ops.filter(o => o.sens && (o.t === 'del' || o.t === 'ins' || o.t === 'sub'));
    if (sensOps.length && !meaning) { C.push('V08'); res.notes.push('اختلاف في كلمة تغيّر الحكم أو المعنى: ' + sensOps.map(o => '«' + (o.s || o.q) + '» (' + o.sens + ')').join('، ')); }
    // ما حذفته علامة الاختصار
    if (T.parts.length > 1) for (let k = 1; k < T.parts.length; k++) {
      const gap = S.slice(T.parts[k - 1].end + 1, T.parts[k].start), sg = gap.filter(w => sensOf(w));
      if (gap.length > 60) res.notes.push('بين أجزاء النقل ' + gap.length + ' كلمة محذوفة بعلامة الاختصار');
      if (sg.length) { C.push('V11'); res.notes.push('حذف الاختصار كلمات قد تقيّد المعنى: ' + sg.slice(0, 4).map(w => '«' + w.r + '»').join('، ')); }
    }
    if (!W0.fn && T.ops.filter(o => o.s).every(o => o.s.br)) { C.push('V09'); res.notes.push('النص عنوان بين معقوفين، وهو من وضع المحقق في الغالب لا من كلام المؤلف'); }
    if (W0.fn) { C.push('V09'); res.notes.push('النص في حاشية المحقق، لا في متن المؤلف: انسبه إلى المحقق'); }
    const bw = before.slice(-14), ri = lastAt(bw, REPORT), oi = lastAt(bw.concat(S.slice(T.start, T.start + 2)), OWN);
    const negBefore = ri > 0 && bw.slice(Math.max(0, ri - 3), ri).some(w => ['لا', 'لم', 'ليس', 'لن'].includes(core(w.h)));
    if (ri >= 0 && oi < ri && !negBefore && !W0.fn) { const rep = hasPhrase(bw.slice(ri), REPORT, false) || bw[ri].r; C.push('V10'); res.notes.push('قبل النص «' + rep + '»: قد يكون المؤلف يحكي قول غيره، فتثبّت من القائل'); }
    // حدّا النقل: كلمة حساسة ملاصقة في الجملة نفسها
    const prevW = before[before.length - 1], lastW = S[T.end], nextW = after[0];
    if (prevW && !ENDP.test(prevW.r) && strongOf(prevW, 'start') && !meaning) { C.push('V08'); C.push('V11'); res.notes.push('قبل بداية النقل مباشرة «' + prevW.r + '» (' + strongOf(prevW, 'start') + ')، وحذفها يغيّر المعنى: ابدأ النقل منها'); }
    const qNeg = T.ops.some(o => o.q && ['لا', 'ليس', 'ما', 'لم', 'لن'].includes(core(o.q.h)));
    const cont = hasPhrase(after.slice(0, 8), qNeg ? CONT.filter(p => p !== 'بل') : CONT, true);
    if (cont) { C.push('V11'); res.notes.push('يتصل النص بعده بـ«' + cont + '»، وقد يقيّده أو ينقضه: اقرأ السياق'); }
    else if (nextW && lastW && !SOFTP.test(lastW.r) && strongOf(nextW, 'end') && !meaning) { C.push('V11'); res.notes.push('الجملة تستمر بعد النقل بـ«' + nextW.r + '» (' + strongOf(nextW, 'end') + ')، وقد يكون في قطعها اجتزاء: أتمّ النقل إلى آخر الجملة'); }
    // الموضع
    const cited = opt.loc ? parseLoc(opt.loc) : null;
    if (cited && res.found.page != null) {
      const samePg = +cited.page === +res.found.page || (res.found.pageEnd != null && +cited.page === +res.found.pageEnd);
      const samePart = cited.part == null || res.found.part == null || +cited.part === +res.found.part;
      if (!(samePg && samePart)) { C.push('V03'); res.notes.push('النص في ' + res.found.loc + ' لا في الموضع المذكور (' + opt.loc + ')'); res.fix = { loc: res.found.loc }; }
    } else if (!cited && opt.loc) res.notes.push('لم أفهم الموضع المذكور «' + opt.loc + '»، فلم أحكم على رقم الصفحة');
    if (opt.edition && T.doc.edition && opt.edition !== T.doc.edition && opt.primary && T.doc.id !== opt.primary) { C.push('V04'); res.notes.push('وُجد النص في ' + T.doc.edition + ' لا في الطبعة المذكورة'); }
    if (tries.length > 1 && !cited) { const t2 = tries[1]; if (t2.doc !== T.doc && t2.sim >= T.sim - .02 && T.sim < 1) { C.push('V15'); res.notes.push('النص قريب في أكثر من مصدر، فحدّد مصدرك'); } }
    let U = [...new Set(C)];
    if (U.some(c => c !== 'V01' && c !== 'V02')) U = U.filter(c => c !== 'V01' && c !== 'V02');
    res.codes = U;
    return res;
  }

  /* ---------- تقسيم نص مصدر مُلصَق إلى صفحات ---------- */
  function parsePages(text, o) {
    o = o || {}; const t = String(text || '').replace(/\r\n?/g, '\n');
    const re = /\[[^\]\n]{0,120}?(?:ج\s*:?\s*([0-9٠-٩]+)\s*[،,]?\s*)?ص\s*:?\s*([0-9٠-٩]+)\s*\]|\(\s*(?:ج\s*:?\s*([0-9٠-٩]+)\s*[،,]?\s*)?ص\s*:?\s*([0-9٠-٩]+)\s*\)|^\s*(?:الجزء\s*:?\s*([0-9٠-٩]+)\s*[-–،,]?\s*)?الصفحة\s*:?\s*([0-9٠-٩]+)\s*$|^\s*ص\s*-?\s*([0-9٠-٩]+)\s*-?\s*$/gm;
    const num = s => s == null ? null : +String(s).replace(/[٠-٩]/g, d => DIG[d]);
    const marks = []; let m;
    while ((m = re.exec(t))) marks.push({ at: m.index, len: m[0].length, part: num(m[1] || m[3] || m[5]), page: num(m[2] || m[4] || m[6] || m[7]) });
    const split = s => { const k = s.search(/^\s*_{5,}\s*$/m); return k < 0 ? { text: s.trim(), foot: '' } : { text: s.slice(0, k).trim(), foot: s.slice(k).replace(/^\s*_{5,}\s*$/m, '').trim() }; };
    if (!marks.length) return [Object.assign({ part: null, page: o.page != null ? o.page : null }, split(t))];
    const after = o.markAfter != null ? o.markAfter : !/^\s*(?:الصفحة|ص\s*-?\s*\d)/m.test(t.slice(marks[0].at, marks[0].at + 20));
    const pages = [];
    if (after) { let prev = 0; marks.forEach(k => { const s = t.slice(prev, k.at); if (s.trim()) pages.push(Object.assign({ part: k.part, page: k.page }, split(s))); prev = k.at + k.len; }); const tail = t.slice(prev); if (tail.trim()) pages.push(Object.assign({ part: marks[marks.length - 1].part, page: marks[marks.length - 1].page + 1 }, split(tail))); }
    else { const head = t.slice(0, marks[0].at); if (head.trim()) pages.push(Object.assign({ part: null, page: null }, split(head))); marks.forEach((k, i) => { const s = t.slice(k.at + k.len, i + 1 < marks.length ? marks[i + 1].at : t.length); if (s.trim()) pages.push(Object.assign({ part: k.part, page: k.page }, split(s))); }); }
    let lastPart = null; pages.forEach(p => { if (p.part != null) lastPart = p.part; else if (lastPart != null) p.part = lastPart; });
    return pages;
  }

  /* ---------- فرق قصير قابل للعرض ---------- */
  const CODE = {
    V01: ['مطابق نصًا وعزوًا', 'ok', 'اعتمده'], V02: ['مطابق بعد تجاهل الفروق الشكلية', 'ok', 'اطّلع على الفروق'], V03: ['مطابق في صفحة أخرى', 'loc', 'صحّح الصفحة'], V04: ['مطابق في طبعة أخرى', 'loc', 'راجع الطبعة'],
    V05: ['اختلاف لفظي محدود', 'diff', 'قابل النصين'], V06: ['سقوط كلمة أو عبارة', 'diff', 'أكمل النقل'], V07: ['زيادة كلمة أو عبارة', 'diff', 'احذف الزيادة'], V08: ['اختلاف قد يغيّر المعنى', 'grave', 'راجعه أولًا'],
    V09: ['النص من حاشية المحقق', 'attr', 'راجع النسبة'], V10: ['المؤلف يحكي قول غيره', 'attr', 'تثبّت من القائل'], V11: ['احتمال اجتزاء مخلّ', 'attr', 'اقرأ السياق'], V12: ['نقل بالمعنى', 'diff', 'راجع الدلالة'],
    V13: ['نص المصدر غير متاح', 'none', 'ارفع نص المصدر'], V14: ['لم يُعثر على النص', 'none', 'وسّع البحث'], V15: ['إحالة ملتبسة', 'none', 'حدّد المصدر'], V16: ['تعذّر الفحص تقنيًا', 'none', 'أعد المحاولة'], V17: ['خطأ محتمل في قراءة النص', 'diff', 'راجع الأصل']
  };
  const ORDER = ['V08', 'V11', 'V09', 'V10', 'V06', 'V07', 'V03', 'V04', 'V05', 'V12', 'V17', 'V15', 'V14', 'V13', 'V16', 'V02', 'V01'];
  const primary = codes => ORDER.find(c => (codes || []).includes(c)) || '';
  const isMatch = codes => (codes || []).length > 0 && (codes || []).every(c => c === 'V01' || c === 'V02');
  const needsReview = codes => (codes || []).some(c => ['V03', 'V04', 'V05', 'V06', 'V07', 'V08', 'V09', 'V10', 'V11', 'V12', 'V14', 'V15', 'V17'].includes(c));

  const API = { VERSION, prep, light, heavy, segments, check, parsePages, parseLoc, locText, CODE, ORDER, primary, isMatch, needsReview, sensOf, _align: align, _lev: lev };
  if (typeof module !== 'undefined' && module.exports) module.exports = API; else root.MIHAK = API;
})(typeof self !== 'undefined' ? self : this);
