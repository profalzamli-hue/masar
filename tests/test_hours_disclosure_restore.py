"""الساعات، وبيان الإفصاح عن الذكاء الاصطناعي، وصيغة المخاطبة، وما بعد الموعد، والنسخ الاحتياطي والاستعادة."""
import json

from playwright.async_api import async_playwright

from common import URL, Checks, new_context, out, run, watch_errors


async def ctxpage(b):
    ctx = await new_context(b, device_scale_factor=2, locale='ar', accept_downloads=True)
    pg = await ctx.new_page()
    errs = []
    watch_errors(pg, errs)
    await pg.goto(URL, wait_until='domcontentloaded'); await pg.wait_for_timeout(600)
    return ctx, pg, errs


async def main():
    C = Checks('hours_disclosure_restore')
    ok = C.ok
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx, pg, errs = await ctxpage(b)
        # researcher, female, project
        await pg.click('[data-act="obRole"][data-role="researcher"]'); await pg.wait_for_timeout(300)
        await pg.fill('#qsTitle', 'بحث الاختبار'); await pg.click('#qsG [data-v="f"]')
        await pg.click('[data-act="obStart"]'); await pg.wait_for_timeout(900)
        g = await pg.evaluate("state.profile.g"); ok('onboarding stores باحثة', g == 'f', g)
        sub = await pg.locator('.greet p').first.inner_text()
        cp = await pg.locator('.compass').first.inner_text() if await pg.locator('.compass').count() else ''
        print('sub:', sub, '| compass:', cp.replace('\n', ' '))
        ok('compass in feminine', 'اربطي ملفك' in cp, cp.replace('\n', ' ')[:80])
        t = await pg.evaluate("femAr('ابدأ بعشر دقائق، وتكفيك اليوم. استرح مطمئنًا، وعُد حين تستطيع. استكمل «المبحث الأول: اكتب»')")
        print(t)
        ok('femAr converts verbs, keeps «user titles»', 'ابدئي' in t and 'استريحي مطمئنةً' in t and 'وعودي حين تستطيعين' in t and '«المبحث الأول: اكتب»' in t, t)
        await pg.screenshot(path=out('f1-today.png'))
        # 1. hours guard
        h = await pg.evaluate("""(()=>{const p=activeProject(); p.sessions.push({id:'x',date:today(),minutes:100000,manual:false}); const n=normProject(p); return [n.sessions.map(s=>s.minutes), ]})()""")
        ok('impossible session clamped on load', h[0] == [600], h)
        h2 = await pg.evaluate("""(()=>{const p=activeProject(); p.sessions=[]; for(let i=0;i<4000;i++) p.sessions.push({id:'s'+i,date:today(),minutes:25,manual:false}); const r=buildReport(p); return [r.h, reportText(r).includes('ساعات العمل المركّز')]})()""")
        ok('impossible total not sent to supervisor', h2 == [0, False], h2)
        h3 = await pg.evaluate("""(()=>{const p=activeProject(); p.sessions=[{id:'a',date:addDays(today(),-3),minutes:45,manual:false},{id:'b',date:today(),minutes:25,manual:false}]; const r=buildReport(p); return [r.h, reportText(r)]})()""")
        ok('real hours still reported', h3[0] == 70 and 'ساعات العمل المركّز' in h3[1], h3[0])
        ok('report says الباحثة', h3[1].startswith('الباحثة'), h3[1][:40])
        # 2. disclosure from one entry
        d = await pg.evaluate("""(()=>{const p=activeProject(); p.aiLog=[normAi({d:today(),tool:'Claude',k:['style'],st:'write',ask:'حسّن عبارة',took:'',rej:'',why:''})]; state.profile.name='نورة'; return ['short','journal','formal'].map(f=>aiDisclosure(p,f,'ar').paras.join(' '))})()""")
        for x in d:
            print('  >', x)
        allt = ' '.join(d)
        ok('no "all stages" overclaim', 'جميع مراحل' not in allt and 'آخر كلمة' not in allt)
        ok('disclosure states the count', 'استعانة واحدة مسجّلة بتاريخ' in allt)
        ok('disclosure feminine', 'أُقرّ أنا الباحثة نورة' in allt and 'استعانت الباحثة' in allt and 'استعانت المؤلفة' in allt)
        de = await pg.evaluate("aiDisclosure(activeProject(),'formal','en').paras.join(' ')")
        ok('english disclosure scoped', 'every stage' not in de and '1 recorded use' in de, de[:90])
        # 4. after the deadline
        await pg.evaluate("""(()=>{const p=activeProject(); p.startDate=addDays(today(),-200); p.deadline=addDays(today(),-1); p.totalPages=150; p.log.push({id:'l1',date:addDays(today(),-5),written:26,read:0,chapterId:'',at:1}); save(); state.ui.dayOpen=true; render();})()""")
        await pg.wait_for_timeout(400)
        body = await pg.locator('body').inner_text()
        ok('no impossible ward number in My Day', 'وِردك ينتظر خطة جديدة' in body and 'ورد الكتابة: ١٢٤' not in body)
        await pg.screenshot(path=out('f2-late.png'))
        await pg.evaluate("state.ui.todayDetails=true; render()"); await pg.wait_for_timeout(200)
        body = await pg.locator('body').inner_text()
        ok('late shown calmly', 'مضى الموعد منذ' in body and 'تأخّر يوم' not in body)
        await pg.evaluate("(()=>{const p=activeProject(); p.target=addDays(today(),60); save(); render();})()"); await pg.wait_for_timeout(200)
        body = await pg.locator('body').inner_text()
        card = await pg.locator('details.acc-card .card').first.inner_text()
        print('CARD:', card.replace('\n', ' | '))
        ok('deadline card follows the new personal date', 'موعدك الشخصي' in card and 'بقي ٦٠' in card)
        await pg.screenshot(path=out('f3-replanned.png'), full_page=False)
        ok('My Day counter reads as tasks', 'مهام' in body or 'مهمتين' in body or 'مهمة' in body)
        # supervisor with no data
        sv = await pg.evaluate("""(()=>{const s=normStudent({studentName:'س'}); return followOf(s).v})()""")
        ok('student without data is not "منتظم"', sv == 'لا تقرير بعد', sv)
        # 5. backup -> restore in a fresh browser
        await pg.evaluate("""(()=>{const p=activeProject(); p.chapters.push({id:'c1',level:'تمهيد',title:'التمهيد',target:30,baseline:4,subAt:'',fileAt:'',q:'',status:'قيد الكتابة',voice:null}); p.juthadat.push({id:'j1',category:'نقل حرفي',text:'قال ابن تيمية: نصٌّ للاختبار',source:'الفتاوى',location:'ج٣ ص١٢',chapterIds:['c1'],createdAt:Date.now()}); p.wdoc={name:'r.docx',pages:8,words:2000,d:today(),at:Date.now(),heads:[{t:'التمهيد',w:2000}],hist:[]}; save();})()""")
        before = await pg.evaluate("JSON.stringify({p:state.projects.map(p=>normProject(p)),g:state.profile.g,n:state.profile.name})")
        async with pg.expect_download() as dl:
            await pg.evaluate("setTimeout(()=>doBackup(),0)")
        d1 = await dl.value
        path = out('backup.json'); await d1.save_as(path)
        with open(path, encoding='utf-8') as fh:
            ok('backup file written', len(fh.read()) > 500)
        ctx2, p2, errs2 = await ctxpage(b)
        await p2.set_input_files('#fileRestore', path); await p2.wait_for_timeout(500)
        btn = p2.locator('.sheet button.danger, .sheet .btn.primary').filter(has_text='استبدل بياناتي')
        ok('restore asks before replacing', await btn.count() > 0)
        await btn.first.click(); await p2.wait_for_timeout(700)
        after = await p2.evaluate("JSON.stringify({p:state.projects.map(p=>normProject(p)),g:state.profile.g,n:state.profile.name})")
        A, B = json.loads(before), json.loads(after)
        for P in A['p'] + B['p']:
            P.pop('id', None)
        ok('restored data identical (projects, chapters, cards, Word link, profile)', A == B)
        await p2.reload(wait_until='domcontentloaded'); await p2.wait_for_timeout(600)
        after2 = await p2.evaluate("[state.projects.length, state.projects[0].juthadat.length, state.projects[0].wdoc && state.projects[0].wdoc.pages, state.profile.g]")
        ok('restored data survives reload', after2 == [1, 1, 8, 'f'], after2)
        ok('no page errors', not errs and not errs2, (errs + errs2)[:3])
        await b.close()
    return C.finish()


if __name__ == '__main__':
    run(main)
