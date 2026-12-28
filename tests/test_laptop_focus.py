"""نسخة اللابتوب: الشريط الجانبي، واختصارات لوحة المفاتيح، ووضع «بلا مشتتات» ونافذته العائمة،
والتقييد السريع دون فقد بيانات، والجوال لا يتغير."""
from playwright.async_api import async_playwright

from common import URL, Checks, new_context, out, run

C = Checks('laptop_focus')
ok = C.ok


async def enter(pg):
    await pg.goto(URL, wait_until='domcontentloaded'); await pg.wait_for_timeout(600)
    await pg.click('[data-act="obRole"][data-role="researcher"]'); await pg.wait_for_timeout(200)
    await pg.click('[data-act="obDemo"]'); await pg.wait_for_timeout(1300)
    await pg.evaluate("closeAllSheets(); hideToast()"); await pg.wait_for_timeout(200)


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        # الجوال: لا أسماء ظاهرة لأزرار الرأس، ولا زر «بلا مشتتات»
        ctx = await new_context(b, locale='ar', is_mobile=True, has_touch=True)
        pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await enter(pg)
        r = await pg.evaluate("[[...document.querySelectorAll('#topActions .dk-l')].some(e=>e.offsetWidth>0), !!document.querySelector('[data-act=dfEnter]') && document.querySelector('[data-act=dfEnter]').offsetWidth>0, document.documentElement.classList.contains('is-desk')]")
        ok('phone header unchanged: labels and focus-mode button hidden', r == [False, False, False], r)
        await pg.screenshot(path=out('lf-phone.png'))
        await ctx.close()

        ctx = await new_context(b, locale='ar', viewport={'width': 1366, 'height': 768})
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await enter(pg)
        r = await pg.evaluate("[document.documentElement.classList.contains('is-desk'), [...document.querySelectorAll('#topActions .dk-l')].filter(e=>e.offsetWidth>0).map(e=>e.textContent)]")
        ok('laptop sidebar rows are labelled', r[0] and 'أدوات الباحث' in r[1] and 'الإعدادات' in r[1] and 'بلا مشتتات' in r[1], r)
        r = await pg.evaluate("(()=>{const t=document.querySelector('#toast'); toast('اختبار'); const s=getComputedStyle(t); return [s.left, s.transform]})()")
        ok('toast sits in the corner, not over content', r[0] == '28px', r)
        await pg.evaluate("hideToast()")
        await pg.evaluate("state.ui.tab='juth'; render()"); await pg.wait_for_timeout(300)
        r = await pg.evaluate("[!!document.querySelector('.jintro'), !!document.querySelector('.jintro-open'), !!document.querySelector('#jlist .jcard') && document.querySelector('#jlist .jcard').getBoundingClientRect().top < innerHeight]")
        ok('notes visible on first laptop screen (intro folded)', r == [False, True, True], r)
        # الاختصارات
        await pg.keyboard.press('Alt+Digit2'); await pg.wait_for_timeout(400)
        ok('Alt+2 opens the plan', await pg.evaluate("state.ui.tab") == 'plan')
        await pg.keyboard.press('Alt+KeyN'); await pg.wait_for_timeout(400)
        await pg.fill('#jText', 'نص من الاختصار'); await pg.keyboard.press('Control+Enter'); await pg.wait_for_timeout(500)
        ok('Alt+N then Ctrl+Enter saves a note', await pg.evaluate("[sheetStack.length, activeProject().juthadat.some(j=>j.text==='نص من الاختصار')]") == [0, True])
        await pg.keyboard.press('Control+KeyK'); await pg.wait_for_timeout(500)
        ok('Ctrl+K opens the toolkit', await pg.evaluate("sheetStack.length") == 1)
        await pg.wait_for_timeout(600); await pg.evaluate("closeAllSheets(); document.activeElement && document.activeElement.blur()"); await pg.wait_for_timeout(300)
        dbg = await pg.evaluate("[sheetStack.length, document.activeElement.tagName]")
        # وضع بلا مشتتات
        await pg.keyboard.press('Alt+KeyZ'); await pg.wait_for_timeout(400)
        r = await pg.evaluate("[dfOn(), getComputedStyle(document.querySelector('.topbar')).display, !!document.querySelector('.demo-banner'), !!document.querySelector('#dfTime'), document.body.classList.contains('df-on')]")
        ok('Alt+Z enters the quiet desk; sidebar and banner hidden', r == [True, 'none', False, True, True], [r, dbg])
        await pg.screenshot(path=out('lf-df.png'))
        await pg.wait_for_timeout(2700); await pg.evaluate("hideToast(); toast('عابرة بلا فعل')")
        ok('passing messages are held in the mode', not await pg.evaluate("document.querySelector('#toast').classList.contains('show')"))
        await pg.evaluate("celebrate('مبارك')")
        ok('celebrations wait until exit', await pg.evaluate("CHEERQ") == 'مبارك')
        n0 = await pg.evaluate("activeProject().juthadat.length"); s0 = await pg.evaluate("state.sources.length")
        await pg.fill('#dfText', 'قاعدة في الاستدلال'); await pg.fill('#dfCite', 'المغني ص٣٤')
        await pg.click('#dfCap [data-dfc="تلخيص"]'); await pg.keyboard.press('Control+Enter'); await pg.wait_for_timeout(400)
        r = await pg.evaluate("""(()=>{const p=activeProject(), j=p.juthadat[p.juthadat.length-1], s=state.sources.find(x=>x.id===j.sourceId)||{};
          const keys=Object.keys(j).sort().join(','); const n=migrate(JSON.parse(JSON.stringify(state))); const jn=n.projects.find(q=>q.id===p.id).juthadat.find(x=>x.id===j.id);
          return [p.juthadat.length, j.category, j.location, s.title, keys, jn.text===j.text && jn.location===j.location && jn.sourceId===j.sourceId && jn.chapterIds.join()===j.chapterIds.join(), j.chapterIds.length]})()""")
        ok('quick note saved with source, page, type and current section', r[0] == n0 + 1 and r[1] == 'تلخيص' and r[2] == 'ص٣٤' and r[3] == 'المغني' and r[6] == 1, r)
        ok('quick note survives normalisation unchanged', r[5] is True, r[4])
        await pg.fill('#dfText', 'ثانية'); await pg.fill('#dfCite', 'المغني ج٢ ص٥'); await pg.click('#dfCap [data-df="save"]'); await pg.wait_for_timeout(300)
        ok('same title without author is linked, not duplicated', await pg.evaluate("state.sources.length") == s0 + 1)
        await pg.click('#dfMsg [data-df="undo"]'); await pg.wait_for_timeout(300)
        ok('undo removes only that note', await pg.evaluate("[activeProject().juthadat.length, state.sources.length]") == [n0 + 1, s0 + 1])
        await pg.fill('#dfText', 'مسودة لم تُقيّد'); await pg.wait_for_timeout(600)
        await pg.reload(); await pg.wait_for_timeout(1400)
        ok('draft and mode survive reload', await pg.evaluate("dfOn()") and await pg.input_value('#dfText') == 'مسودة لم تُقيّد')
        await pg.evaluate("document.activeElement.blur()")
        await pg.click('.df [data-df="toggle"]'); await pg.wait_for_timeout(1200)
        ok('session starts in place, no full-screen overlay', await pg.evaluate("[!!state.timer.startedAt, !!document.querySelector('#focusOv'), document.querySelector('#dfTb').dataset.k]") == [True, False, 'run'])
        ok('tab title shows remaining time', '· مَسار' in await pg.title())
        # النافذة العائمة
        if await pg.evaluate("dfPipOK()"):
            await pg.click('[data-act="dfPip"]'); await pg.wait_for_timeout(1500)
            pp = ctx.pages[-1]
            ok('floating window opens with timer', pp != pg and len(await pp.locator('#dpTime').inner_text()) == 5)
            await pp.fill('#dpText', 'من النافذة العائمة'); await pp.click('[data-df="save"]'); await pp.wait_for_timeout(400)
            ok('note from floating window lands in the data', await pg.evaluate("activeProject().juthadat.some(j=>j.text==='من النافذة العائمة')"))
            await pp.click('[data-df="toggle"]'); await pp.wait_for_timeout(300)
            ok('floating window pauses the session', await pg.evaluate("!state.timer.startedAt && state.timer.elapsedMs>0"))
            await pp.close(); await pg.wait_for_timeout(400)
            ok('closing the floating window keeps mode and draft', await pg.evaluate("[dfOn(), DF.pip]") == [True, None])
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(400)
        r = await pg.evaluate("[dfOn(), state.ui.df, getComputedStyle(document.querySelector('.topbar')).display !== 'none']")
        ok('Esc leaves the mode', r == [False, 0, True], r)
        # الخروج التلقائي بعد جلسة بدأت تلقائيًا
        await pg.evaluate("Object.assign(state.ui,{dfAuto:true}); Object.assign(state.timer,{duration:0.05,startedAt:null,elapsedMs:0}); save(); A.timerToggle()"); await pg.wait_for_timeout(400)
        ok('auto entry on session start', await pg.evaluate("[dfOn(), DF.auto, !!document.querySelector('#focusOv')]") == [True, True, False])
        await pg.wait_for_timeout(4200)
        ok('session end shows a calm done state', 'أتممت الجلسة' in (await pg.locator('.df-done').inner_text() if await pg.locator('.df-done').count() else ''))
        await pg.wait_for_timeout(3000)
        ok('auto mode leaves by itself after the session', await pg.evaluate("dfOn()") is False)
        # مراجعة مستقلة: لا فقد للمسودة
        await pg.evaluate("dfEnter('manual')"); await pg.wait_for_timeout(300)
        await pg.click('#dfText'); await pg.keyboard.type('مسودة طويلة'); await pg.keyboard.press('Escape'); await pg.keyboard.press('Escape'); await pg.wait_for_timeout(600)
        ok('fast exit right after typing keeps the draft', await pg.evaluate("[dfOn(), (JSON.parse(localStorage.getItem('masar_df_draft')||'{}').text||'')]") == [False, 'مسودة طويلة'])
        await pg.evaluate("dfEnter('manual')"); await pg.wait_for_timeout(300)
        await pg.click('#dfText'); await pg.keyboard.type(' ثم'); await pg.reload(); await pg.wait_for_timeout(1300)
        ok('reload right after typing keeps the last letters', await pg.input_value('#dfText') == 'مسودة طويلة ثم')
        await pg.evaluate("state.ui.dfCh=''; save(); render()"); await pg.wait_for_timeout(200)
        ok('whole project can be chosen as the place', await pg.evaluate("[dfCh(activeProject()), document.querySelector('#dfChSel').value]") == [None, ''])
        await pg.evaluate("hideToast(); toast('وصلت نسخة جديدة من مَسار', { label: 'حدّث الآن', fn: () => {} })")
        ok('background prompts with a button stay quiet in the mode', not await pg.evaluate("document.querySelector('#toast').classList.contains('show')"))
        await pg.evaluate("document.activeElement.blur()")
        # النافذة بجانب Word: الوضع يبقى عاملًا
        await pg.set_viewport_size({'width': 700, 'height': 800}); await pg.wait_for_timeout(600)
        r = await pg.evaluate("[document.documentElement.classList.contains('is-desk'), dfOn(), !!document.querySelector('.df'), getComputedStyle(document.querySelector('.topbar')).display, getComputedStyle(document.querySelector('#navMob')).display]")
        ok('half-screen window beside Word keeps the quiet desk', r == [False, True, True, 'none', 'none'], r)
        n1 = await pg.evaluate("activeProject().juthadat.length")
        await pg.fill('#dfText', 'جذاذة بجانب Word'); await pg.click('#dfCap [data-df="save"]'); await pg.wait_for_timeout(300)
        ok('saving still works in the narrow window', await pg.evaluate("activeProject().juthadat.length") == n1 + 1)
        await pg.click('[data-act="dfExit"]'); await pg.wait_for_timeout(400)
        ok('exit in the narrow window returns the normal app', await pg.evaluate("[dfOn(), !!document.querySelector('.df')]") == [False, False])
        ok('no page errors', not errs, errs[:3])
        await ctx.close(); await b.close()
    return C.finish()

run(main)
