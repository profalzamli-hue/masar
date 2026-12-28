"""سلامة النسخ عند الباحث: بصمة لكل نسخة داخلية، وفحص استعادة شهري لا يمسّ البيانات، وكشف التلف،
وتنبيه عند نقص مفاجئ في الجذاذات مع استعادة نسخة الأمس."""
from playwright.async_api import async_playwright

from common import URL, Checks, new_context, out, run

C = Checks('backup_safety')
ok = C.ok


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await new_context(b, device_scale_factor=2, locale='ar')
        pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL, wait_until='domcontentloaded'); await pg.wait_for_timeout(600)
        await pg.click('[data-act="obRole"][data-role="researcher"]'); await pg.wait_for_timeout(200)
        await pg.fill('#qsTitle', 'بحث النسخ'); await pg.click('[data-act="obStart"]'); await pg.wait_for_timeout(900)
        await pg.evaluate("HQ.url = HQ.url || 'https://script.google.com/x'")
        await pg.evaluate("""(()=>{ closeAllSheets(); const p=activeProject(); for(let i=0;i<30;i++) p.juthadat.push({id:'j'+i,category:'تعليق الباحث',text:'فكرة '+i,chapterIds:[],createdAt:i}); p.log.push({id:'l1',date:today(),written:2,read:0,at:1}); save(); })()""")
        # yesterday's snapshot with 30 notes
        r = await pg.evaluate("""(async()=>{ await IDB.del('snapx'); const x = await snapTake('day'); x.day = addDays(today(), -1); const ix = await snapList(); ix[0].day = x.day; await IDB.set('snapx', ix); STOR.snaps = ix; return [!!x.h, x.h.length, x.n.j, x.n.lg]; })()""")
        ok('snapshot stores fingerprint and counts', r[0] and r[1] == 24 and r[2] == 30 and r[3] == 1, r)
        r = await pg.evaluate("(async()=>{ const v = await restoreTest(true); return [v.ok, v.n.j, !!vfyGet()]; })()")
        ok('restore test reads the copy without touching data', r == [True, 30, True] and await pg.evaluate("activeProject().juthadat.length") == 30, r)
        # corrupt the stored copy: fingerprint catches it
        r = await pg.evaluate("""(async()=>{ const x = STOR.snaps[0]; const d = await IDB.get('snapd:'+x.id); await IDB.set('snapd:'+x.id, d.replace('فكرة 3','فكرة ٣')); const v = await snapVerify(x); await IDB.set('snapd:'+x.id, d); return v; })()""")
        ok('changed copy detected by fingerprint', r.get('ok') is False and r.get('why') == 'hash', r)
        # sudden loss
        await pg.evaluate("(()=>{ const p=activeProject(); p.juthadat.splice(0, 12); save(); state.ui.tab='today'; render(); })()"); await pg.wait_for_timeout(300)
        t = await pg.locator('.nudge.warn').first.inner_text() if await pg.locator('.nudge.warn').count() else ''
        ok('sudden loss alarm in today view', 'نقصت الجذاذات فجأة' in t and '٣٠' in t and '١٨' in t, t)
        await pg.screenshot(path=out('b1-alarm.png'))
        await pg.locator('.nudge.warn [data-act=restoreSnap]').click(); await pg.wait_for_timeout(500)
        await pg.locator('.sheet button', has_text='استبدل بياناتي').first.click(); await pg.wait_for_timeout(800)
        ok('yesterday copy restored', await pg.evaluate("activeProject().juthadat.length") == 30)
        # own deletion: dismiss
        await pg.evaluate("(()=>{ const p=activeProject(); p.juthadat.splice(0, 12); save(); render(); })()"); await pg.wait_for_timeout(300)
        await pg.locator('.nudge.warn [data-act=anomOk]').click(); await pg.wait_for_timeout(300)
        ok('dismissed alarm stays hidden', await pg.locator('.nudge.warn').count() == 0)
        ok('small changes do not alarm', await pg.evaluate("(()=>{ localStorage.removeItem('masar_anom'); const p=activeProject(); while(p.juthadat.length<27) p.juthadat.push({id:'k'+p.juthadat.length,category:'تعليق الباحث',text:'x',chapterIds:[],createdAt:1}); return dataAnomaly(); })()") is None)
        # trust card shows the test
        await pg.evaluate("A.settingsOpen ? A.settingsOpen() : null"); await pg.wait_for_timeout(200)
        html = await pg.evaluate("trustRows()")
        ok('trust card reports the restore test', 'فحص الاستعادة' in html and 'تطابقت بصمتها' in html, html[:80])
        # week-1 return bucket and error codes (anonymous counters)
        r = await pg.evaluate("""(()=>{ const sent=[]; const o=hqSend; hqSend = d => sent.push(d.ev+':'+d.x); const t=today();
          localStorage.setItem(HQD, JSON.stringify({ first: addDays(t,-3), w1: [addDays(t,-2)] })); pingDaily();
          const mid = JSON.parse(localStorage.getItem(HQD)).w1.length;
          localStorage.setItem(HQD, JSON.stringify({ first: addDays(t,-8), w1: [addDays(t,-6), addDays(t,-5), addDays(t,-2)] })); pingDaily();
          const after = 'w1' in JSON.parse(localStorage.getItem(HQD));
          localStorage.setItem(HQD, JSON.stringify({ first: addDays(t,-40) })); pingDaily();
          errMark('idb'); errMark('idb'); errMark('nonsense'); hqSend = o; return [mid, after, sent.filter(x=>/^(wk1|err)/.test(x))]; })()""")
        ok('week-1: days tracked, one bucket sent on day 8, old devices skipped', r[0] == 2 and r[1] is False and r[2] == ['wk1:2-3', 'err:idb'], r)
        ok('no page errors', not errs, errs[:3])
        await ctx.close(); await b.close()
    return C.finish()

run(main)
