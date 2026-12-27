"""ربط ملف Word: رابط المهمة، نسبة الصفحات إلى «التمهيد»، التحديث، التقرير، واستلام المشرف."""
from playwright.async_api import async_playwright

import make_docx
from common import OUT, URL, Checks, new_context, out, run, watch_errors


async def main():
    C = Checks('word_link')
    ok = C.ok
    v1, v2 = (str(p) for p in make_docx.ensure(OUT))
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await new_context(b, device_scale_factor=2, locale='ar')
        # منتقي الملفات القديم <input type=file> بدل showOpenFilePicker ليلتقطه Playwright
        await ctx.add_init_script('delete window.showOpenFilePicker; delete Window.prototype.showOpenFilePicker;')
        pg = await ctx.new_page()
        errs = []
        watch_errors(pg, errs)
        # 1. new user opens the supervisor's task link
        await pg.goto(URL + '?do=tool:wdoc', wait_until='domcontentloaded'); await pg.wait_for_timeout(900)
        ok('deep link lands on researcher form', await pg.locator('#qsTitle').count() == 1)
        ok('pending link stored', await pg.evaluate("!!localStorage.getItem('masar_do')"))
        await pg.screenshot(path=out('e1-welcome.png'))
        await pg.fill('#qsTitle', 'منهج ابن تيمية في الاستدلال')
        await pg.fill('#qsPages', '150')
        await pg.click('[data-act="obStart"]'); await pg.wait_for_timeout(1500)
        sheet = await pg.locator('.sheet').last.inner_text() if await pg.locator('.sheet').count() else ''
        ok('link opens Word tool after creating', 'اختر ملف رسالتك' in sheet, sheet[:60].replace('\n', ' '))
        await pg.screenshot(path=out('e2-after-start.png'))
        await pg.evaluate("closeAllSheets()"); await pg.wait_for_timeout(300)
        txt = await pg.locator('main, #app, body').first.inner_text()
        ok('Today invites Word link once', 'تكتب في Word؟ اربط ملفك مرة' in txt)
        ok('no repeated "وِرد اليوم" next step', 'خطوتك التالية' not in txt or 'وِرد اليوم:' not in txt)
        await pg.screenshot(path=out('e3-today.png'))
        # add chapter التمهيد (as the guide asks)
        await pg.evaluate("""(()=>{const p=activeProject(); p.chapters.push({id:'chT',level:'تمهيد',title:'التمهيد',target:30,baseline:0,subAt:'',fileAt:'',q:'',status:'لم يبدأ',voice:null}); p.chapters.push({id:'ch1',level:'فصل',title:'الفصل الأول: الاستدلال بالنص',target:40,baseline:0,subAt:'',fileAt:'',q:'',status:'لم يبدأ',voice:null}); save(); render();})()""")
        await pg.wait_for_timeout(300)
        ok('with chapters, compass still invites Word (not manual log)', 'تكتب في Word؟ اربط ملفك مرة' in await pg.locator('body').inner_text())
        # 2. link file v1 (8 pages). setTimeout: لا يُنتظر evaluate حتى يُغلق المنتقي (قفل ميت)
        async with pg.expect_file_chooser() as fc:
            await pg.evaluate("setTimeout(() => A.wdSync(), 0)")
        f = await fc.value; await f.set_files(v1); await pg.wait_for_timeout(1200)
        sh = await pg.locator('.sheet').last.inner_text()
        print('---SHEET---\n', sh)
        ok('sheet previews chapter attribution', 'يُحسب «التمهيد»' in sh)
        ok('sheet keeps stated remaining (150 -> 158)', '١٥٨' in sh and '١٥٠' in sh)
        await pg.screenshot(path=out('e4-linked.png'))
        await pg.click('[data-act="wdMatch"]'); await pg.wait_for_timeout(600)
        st = await pg.evaluate("""(()=>{const p=activeProject(),c=calc(p),ch=p.chapters.find(x=>x.id==='chT'),c1=p.chapters.find(x=>x.id==='ch1');return {w:c.written,t:c.target,chw:chapterWritten(p,ch),st:ch.status,c1:chapterWritten(p,c1),c1s:c1.status,left:p.leftAt}})()""")
        print(st)
        ok('after match: 8 of 158', st['w'] == 8 and st['t'] == 158, st)
        ok('after match: التمهيد has 8, status writing', st['chw'] == 8 and st['st'] == 'قيد الكتابة')
        ok('other chapter untouched', st['c1'] == 0 and st['c1s'] == 'لم يبدأ')
        txt = await pg.locator('body').inner_text()
        ok('invite gone after linking', 'تكتب في Word؟ اربط ملفك مرة' not in txt)
        # 3. update file v2 (12 pages)
        async with pg.expect_file_chooser() as fc:
            await pg.evaluate("setTimeout(() => A.wdSync(), 0)")
        f = await fc.value; await f.set_files(v2); await pg.wait_for_timeout(1200)
        toastT = await pg.evaluate("[...document.querySelectorAll('.toast,.undo,[role=status]')].map(x=>x.innerText).join(' | ')")
        print('toast:', toastT)
        st = await pg.evaluate("""(()=>{const p=activeProject(),c=calc(p),ch=p.chapters.find(x=>x.id==='chT');return {w:c.written,t:c.target,chw:chapterWritten(p,ch),log:p.log.map(e=>[e.written,e.chapterId,e.via])}})()""")
        print(st)
        ok('update: 12 of 158, all in التمهيد', st['w'] == 12 and st['chw'] == 12 and st['t'] == 158, st)
        ok('toast names the chapter', '«التمهيد»' in toastT)
        # 4. submit for review + report
        await pg.evaluate("(()=>{const p=activeProject(); p.chapters.find(x=>x.id==='chT').status='قيد المراجعة'; p.chapters.find(x=>x.id==='chT').subAt=today(); state.profile.name='الباحثة'; save(); render();})()")
        await pg.evaluate("A.reportSheet()"); await pg.wait_for_timeout(500)
        await pg.locator('[data-change="rptFile"]').check(); await pg.wait_for_timeout(600)
        rep = await pg.locator('.sheet .box').last.inner_text()
        print('---REPORT---\n', rep)
        lines = rep.split('\n')
        ok('report: chapters right after deadline', len(lines) > 3 and lines[3].startswith('الفصول'))
        ok('report: التمهيد 12/30 and file sent', '(١٢/٣٠)' in rep and 'وأُرسل ملفه' in rep)
        ok('report: no zero reading line', 'قراءة ٠' not in rep and '٠ صفحة' not in rep)
        await pg.screenshot(path=out('e5-report.png'))
        # 5. supervisor receives
        r = await pg.evaluate("buildReport(activeProject())")
        ctx2 = await new_context(b, locale='ar')
        p2 = await ctx2.new_page()
        watch_errors(p2, errs, 'sup:')
        await p2.goto(URL, wait_until='domcontentloaded'); await p2.wait_for_timeout(600)
        await p2.evaluate("(r)=>{state.role='supervisor';state.onboarded=true;save();applyReport(r);save();render();}", r)
        await p2.wait_for_timeout(400)
        s2 = await p2.evaluate("(()=>JSON.stringify(state.students[0].lastReport.data.ch))()")
        ok('supervisor got chapter tuple with file date', 'قيد المراجعة' in s2 and r['ch'][0][6] != '', s2[:120])
        # 6. pace wording
        h = await pg.content()
        ok('no blame pace wording on Today', 'يحتاج تسريع الوتيرة' not in h and 'دون الورد المطلوب' not in h)
        ok('no page errors', not errs, errs[:3])
        await b.close()
    return C.finish()


if __name__ == '__main__':
    run(main)
