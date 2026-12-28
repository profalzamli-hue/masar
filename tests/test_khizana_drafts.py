"""أدوات الخزانة الجديدة: ترجمة عَلَم، وتخريج الحديث (ومن حارس العزو)، والمعاجم مع المصطلح،
وملاحظات الطبعة، وإكمال بيانات المصدر من بطاقة الكتاب والترتيب بالوفاة، وبطاقة صفّاف.
الردود من tests/fixtures/kz_ops.json، وهي مخرجات khzShape_ في الخادم على ردود حقيقية من الخزانة."""
import json
import pathlib

from playwright.async_api import async_playwright

from common import URL, Checks, new_context, out, run

C = Checks('khizana_drafts')
ok = C.ok
FX = json.loads((pathlib.Path(__file__).parent / 'fixtures' / 'kz_ops.json').read_text(encoding='utf-8'))
SENT = []
OLD_SERVER = {'on': False}


async def hq(route):
    req = route.request
    if req.method != 'POST':
        return await route.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'}, body='{"ok":true}')
    try:
        d = json.loads(req.post_data or '{}')
    except Exception:
        d = {}
    body = {'ok': True}
    if d.get('t') == 'khz':
        SENT.append(d)
        op = d.get('op')
        if OLD_SERVER['on'] and op in ('author', 'narr', 'narrp', 'lex', 'hloc', 'issues', 'book'):
            body = {'ok': False, 'err': 'bad'}
        elif op in FX:
            body = {'ok': True, 'data': FX[op]}
        elif op == 'find':
            body = {'ok': True, 'data': [{'book_id': 657, 'book': 'صفة صلاة النبي', 'author': 'الألباني', 'death': 1420}]}
        else:
            body = {'ok': False, 'err': 'bad'}
    await route.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'}, body=json.dumps(body, ensure_ascii=False))


async def fresh(b):
    ctx = await new_context(b, device_scale_factor=2, locale='ar')
    await ctx.route(lambda u: u.startswith('https://script.google.com/'), hq)
    await ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=URL)
    pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(URL, wait_until='domcontentloaded'); await pg.wait_for_timeout(600)
    await pg.click('[data-act="obRole"][data-role="researcher"]'); await pg.wait_for_timeout(200)
    await pg.fill('#qsTitle', 'بحث الخزانة'); await pg.click('[data-act="obStart"]'); await pg.wait_for_timeout(900)
    await pg.evaluate("closeAllSheets(); state.mk.kz.ok = today(); save(); render();")
    return ctx, pg, errs


async def sheet(pg):
    return (await pg.locator('.sheet').last.inner_text()).replace('\n', ' ')


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx, pg, errs = await fresh(b)

        # ---------- 1. pure builders ----------
        r = await pg.evaluate("""(F)=>[kzAlamDraftA(F.author[0]), kzAlamDraftA(F.author[1]), kzAlamDraftN(F.narrp), kzTakhrij(F.hloc), JSON.stringify(kzEdParse(F.book))]""", FX)
        ok('author draft: name, death, works, Zirikli', r[0].startswith('هو إبراهيم بن موسى') and '(ت ٧٩٠هـ)' in r[0] and 'الموافقات' in r[0] and 'الاعتصام' in r[0] and 'الأعلام للزركلي، ج…، ص…' in r[0] and '[' not in r[0], r[0])
        ok('author draft with birth year', '(٥٣٨-٥٩٠هـ)' in r[1] and 'مام القراء' in r[1], r[1][:120])
        ok('narrator draft: name, kunya, dates, Tahdhib entry', 'سفيان بن سعيد' in r[2] and 'أبو عبد الله' in r[2] and '(٩٧-١٦١هـ)' in r[2] and 'تهذيب الكمال للمزي (ترجمة ٢٤٠٧)' in r[2] and 'ثقة' not in r[2], r[2])
        ok('takhrij grouped by book, numbers deduped', r[3] == 'أخرجه البخاري (١، ٥٤، ٢٥٢٩)، ومسلم (١٩٠٧)، وأبو داود (٢٢٠١)، والترمذي (١٦٤٧)، والنسائي (٧٥، ٣٤٣٧)، والطيالسي في مسنده (٣٧)، وابن الجارود في المنتقى (٧١).', r[3])
        e = json.loads(r[4])
        ok('edition card parsed: publisher, place, death', e.get('publisher') == 'مكتبة المعارف للنشر والتوزيع' and e.get('place') == 'الرياض' and e.get('death') == '1420' and 'editor' not in e, r[4])
        r = await pg.evaluate("""JSON.stringify(kzEdParse({edition:'الكتاب: درء\\rالمؤلف: ابن تيمية (ت ٧٢٨هـ)\\rتحقيق: الدكتور محمد رشاد سالم\\rالناشر: جامعة الإمام محمد بن سعود الإسلامية، المملكة العربية السعودية\\rالطبعة: الثانية، ١٤١١ هـ - ١٩٩١ م', death:728}))""")
        e = json.loads(r)
        ok('edition card: editor, edition, hijri year', e.get('editor') == 'الدكتور محمد رشاد سالم' and e.get('edition') == 'الثانية' and e.get('year') == '1411' and e.get('place') == 'المملكة العربية السعودية', r)

        # ---------- 2. biography tool ----------
        await pg.evaluate("A.kzTool({v:'alam'})"); await pg.wait_for_timeout(300)
        await pg.fill('#kzAq', 'الشاطبي'); await pg.evaluate("A.kzAlamGo()"); await pg.wait_for_timeout(500)
        t = await sheet(pg)
        ok('biography search lists authors and narrators', 'من المؤلفين' in t and 'من رواة الحديث' in t and 'الشاطبي الأصولي' in t and 'سفيان الثوري' in t, t[:160])
        await pg.screenshot(path=out('kz1-alam-list.png'))
        await pg.locator('[data-act=kzAlamA][data-i="0"]').click(); await pg.wait_for_timeout(400)
        v = await pg.input_value('#kzDr')
        ok('author draft sheet opens with editable draft', v.startswith('هو إبراهيم'), v[:60])
        await pg.locator('[data-act=kzDrCopy]').click(); await pg.wait_for_timeout(300)
        clip = await pg.evaluate("navigator.clipboard.readText()")
        ok('copy gives the draft', clip == v.strip(), clip[:40])
        await pg.screenshot(path=out('kz2-alam-draft.png'))
        await pg.evaluate("closeSheet()"); await pg.wait_for_timeout(250)
        await pg.locator('[data-act=kzAlamN][data-i="0"]').click(); await pg.wait_for_timeout(500)
        t = await sheet(pg)
        ok('narrator sheet: program grade marked as summary, critics as chips', 'تلخيص لا قول ناقد' in t and 'شعبة' in t, t[:200])
        await pg.locator('[data-act=kzDrAdd][data-i="0"]').click(); await pg.wait_for_timeout(150)
        v = await pg.input_value('#kzDr')
        ok('critic statement inserted before «ينظر»', 'قال شعبة بن الحجاج بن الورد (ت ١٦٠هـ): «أمير المؤمنين في الحديث». ينظر:' in v, v)
        await pg.screenshot(path=out('kz3-narrator.png'))
        await pg.evaluate("closeAllSheets()")

        # ---------- 3. term + lexicon ----------
        await pg.evaluate("A.kzTool({v:'term'})"); await pg.wait_for_timeout(300)
        await pg.fill('#kzMq', 'التوكل'); await pg.evaluate("A.kzTermGo()"); await pg.wait_for_timeout(500)
        t = await sheet(pg)
        ok('term shows both: lexicon and thesaurus', 'لغةً: مادته في المعاجم' in t and 'اصطلاحًا' in t and 'مقاييس اللغة' in t, t[:200])
        await pg.evaluate("A.kzLexCopy()"); await pg.wait_for_timeout(250)
        clip = await pg.evaluate("navigator.clipboard.readText()")
        ok('lexicon reference copied with death and volume/page', clip == 'ينظر: العين، الخليل بن أحمد (ت ١٧٠هـ)، ج٥، ص٤٠٥؛ ومقاييس اللغة، ابن فارس (ت ٣٩٥هـ)، ج٦، ص١٣٦.', clip)
        await pg.screenshot(path=out('kz4-term-lex.png'))
        await pg.evaluate("closeAllSheets()")

        # ---------- 4. takhrij from hadith tool and from the attribution guard ----------
        await pg.evaluate("A.kzTool({v:'hadith'})"); await pg.wait_for_timeout(300)
        await pg.fill('#kzHq', 'كل أمتي معافى'); await pg.evaluate("A.kzHadGo()"); await pg.wait_for_timeout(500)
        n = await pg.locator('[data-act=kzTakh]').count()
        ok('hadith result offers a takhrij footnote', n >= 1, n)
        await pg.locator('[data-act=kzTakh]').first.click(); await pg.wait_for_timeout(500)
        v = await pg.input_value('#kzDr')
        ok('takhrij sheet with draft', v.startswith('أخرجه البخاري'), v[:50])
        await pg.locator('[data-act=kzDrAdd][data-i="0"]').click(); await pg.wait_for_timeout(150)
        v = await pg.input_value('#kzDr')
        ok('grading appended on request only', v.endswith('وقال الألباني: «صحيح».'), v[-40:])
        await pg.screenshot(path=out('kz5-takhrij.png'))
        last = [x for x in SENT if x.get('op') == 'hloc'][-1]
        ok('takhrij asks by hadith key', last.get('key') == 2215, last)
        await pg.evaluate("closeAllSheets()")
        r = await pg.evaluate("""(async()=>{ const g = await guardCheck('قال رسول الله ﷺ: «إنما الأعمال بالنيات وإنما لكل امرئ ما نوى». وهذا أصل.'); return g.map(x=>[x.k, (x.hq||[]).length]); })()""")
        ok('guard keeps the untakhrij hadith text', r == [['orange', 1]], r)
        await pg.evaluate("""(async()=>{ AID.mode='guard'; AID.text='قال رسول الله ﷺ: «إنما الأعمال بالنيات وإنما لكل امرئ ما نوى». وهذا أصل.'; AID.guard = await guardCheck(AID.text); A.guardTakh({i:0, j:0}); })()"""); await pg.wait_for_timeout(600)
        last = [x for x in SENT if x.get('op') == 'hloc'][-1]
        ok('guard «خرّج» sends the hadith text', 'إنما الأعمال بالنيات' in last.get('q', ''), last.get('q', '')[:40])
        ok('takhrij sheet opened from guard', (await pg.locator('#kzDr').count()) == 1)
        await pg.evaluate("closeAllSheets()")

        # ---------- 5. sources: fill from book card, death sort, issues ----------
        await pg.evaluate("""(()=>{ state.sources.push({id:'s1',title:'صفة صلاة النبي',author:'الألباني',editor:'',publisher:'',place:'',edition:'',year:'',death:''},{id:'s2',title:'أ كتاب حديث',author:'معاصر',editor:'',publisher:'دار',place:'',edition:'',year:'',death:''},{id:'s3',title:'الرسالة',author:'الشافعي',editor:'أحمد شاكر',publisher:'',place:'',edition:'',year:'',death:'204'}); state.mk.kz.books.s1={id:657,title:'صفة صلاة النبي',author:'الألباني'}; save(); A.srcList(); })()"""); await pg.wait_for_timeout(300)
        t = await sheet(pg)
        ok('sources list offers fill from Khizana and death sort', 'إكمال بيانات مصادرك' in t and 'بوفاة المؤلفين' in t, t[:200])
        await pg.locator('[data-act=srcKzFillAll]').click(); await pg.wait_for_timeout(700)
        r = await pg.evaluate("JSON.stringify(state.sources.find(s=>s.id==='s1'))")
        s1 = json.loads(r)
        ok('batch fill writes only empty fields', s1['publisher'] == 'مكتبة المعارف للنشر والتوزيع' and s1['place'] == 'الرياض' and s1['death'] == '1420' and s1['author'] == 'الألباني', r)
        t = await sheet(pg)
        ok('fill offer disappears after trying (no nagging)', 'إكمال بيانات مصادرك' not in t, t[:120])
        await pg.locator('[data-act=srcSortSet][data-v=d]').click(); await pg.wait_for_timeout(200)
        r = await pg.evaluate("srcSorted().map(s=>s.id)")
        ok('death sort: by death, undated last', r == ['s3', 's1', 's2'], r)
        bib = await pg.evaluate("srcSorted().map(s=>s.title).join('|')")
        ok('bibliography follows chosen order', bib.startswith('الرسالة|صفة'), bib)
        await pg.screenshot(path=out('kz6-sources.png'))
        await pg.evaluate("closeAllSheets(); A.editSrc({id:'s3'})"); await pg.wait_for_timeout(300)
        ok('edit form has death field', (await pg.input_value('#sDeath')) == '204')
        await pg.evaluate("closeAllSheets(); A.editSrc({id:'s1'})"); await pg.wait_for_timeout(300)
        await pg.evaluate("document.querySelector('#sPub').value=''"); await pg.locator('[data-act=srcKzFill]').click(); await pg.wait_for_timeout(500)
        ok('single fill fills the form, not the record', (await pg.input_value('#sPub')) == 'مكتبة المعارف للنشر والتوزيع')
        await pg.evaluate("closeAllSheets()")
        r = await pg.evaluate("(async()=>{ const c = await kzIssues(657); const c2 = await kzIssues(657); return [c.n, c.L[0], c2 === c, kzNormSt(state.mk.kz).iss[657].n]; })()")
        n_iss = len([x for x in SENT if x.get('op') == 'issues'])
        ok('book issues fetched once and cached', r[0] == 1 and 'تصحيف' in r[1] and r[3] == 1 and n_iss == 1, [r, n_iss])
        h = await pg.evaluate("kzIssHtml(state.mk.kz.iss[657])")
        ok('issue warning text', 'ملاحظة مفتوحة' in h, h[:120])

        # ---------- 6. old server: graceful ----------
        OLD_SERVER['on'] = True
        await pg.evaluate("A.kzTool({v:'alam'})"); await pg.wait_for_timeout(300)
        await pg.fill('#kzAq', 'ابن القيم'); await pg.evaluate("A.kzAlamGo()"); await pg.wait_for_timeout(500)
        t = await sheet(pg)
        ok('old server: clear message, no crash', 'تحتاج تحديث خادم' in t, t[-120:])
        await pg.evaluate("closeAllSheets()")
        await pg.evaluate("A.kzTool({v:'term'})"); await pg.wait_for_timeout(300)
        await pg.fill('#kzMq', 'المرجئة'); await pg.evaluate("A.kzTermGo()"); await pg.wait_for_timeout(500)
        t = await sheet(pg)
        ok('old server: term still works without lexicon', 'اصطلاحًا' in t and 'تحتاج تحديث' not in t, t[:120])
        OLD_SERVER['on'] = False
        await pg.evaluate("closeAllSheets()")

        # ---------- 7. Saffaf card + markdown ----------
        await pg.evaluate("""(()=>{ const p=activeProject(); p.chapters.push({id:'c1',level:'فصل',title:'الأول',target:10,baseline:0,status:'قيد الكتابة'}); p.juthadat.push({id:'j1',category:'نقل حرفي',text:'نص منقول',sourceId:'s3',source:'الرسالة',location:'ص٥',chapterIds:['c1'],createdAt:1}); p.stages=[{id:'st1',name:'تحرير الفصول والكتابة',done:true,start:addDays(today(),-90),end:addDays(today(),-5)},{id:'st2',name:'المراجعة العلمية والتدقيق',done:false,start:addDays(today(),-5),end:addDays(today(),40)}]; save(); state.ui.tab='plan'; state.ui.psec='stages'; render(); })()"""); await pg.wait_for_timeout(400)
        md = await pg.evaluate("juthMd(activeProject())")
        ok('markdown export: headings and footnotes', '# جذاذات: بحث الخزانة' in md and '## فصل: الأول' in md and '«نص منقول»[^1]' in md and '[^1]: ' in md, md[-120:])
        cards = await pg.evaluate("saffafCard(activeProject(), calc(activeProject()))")
        ok('Saffaf card in review stage (or near the end)', ('صفّاف' in cards) == (await pg.evaluate("(()=>{const c=currentStage(activeProject().stages); return !!(c && /المراجعة|التسليم|المناقشة/.test(c.name)) || calc(activeProject()).donePct>=70})()")), cards[:80])
        cur = await pg.evaluate("(currentStage(activeProject().stages)||{}).name")
        ok('test project is in the review stage', 'المراجعة' in (cur or ''), cur)
        n = await pg.locator('a[href="https://iiammar.com/saffaf2/"]').count()
        ok('Saffaf link visible in stages view', n == 1, n)
        await pg.locator('a[href="https://iiammar.com/saffaf2/"]').scroll_into_view_if_needed(); await pg.wait_for_timeout(200)
        await pg.screenshot(path=out('kz7-saffaf.png'), full_page=False)

        ok('no page errors', not errs, errs[:3])
        await ctx.close(); await b.close()
    return C.finish()

run(main)
