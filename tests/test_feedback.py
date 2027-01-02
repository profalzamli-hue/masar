"""الملاحظات على مَسار: طرق قريبة إليها، وإرسال مؤكَّد لا يقال فيه «وصلت» إلا إن وصلت، ومسودة لا تضيع،
ودعوة واحدة لا تتكرر. لا يُرسل شيء من بحث الباحث."""
import json

from playwright.async_api import async_playwright

from common import URL, Checks, new_context, out, run

C = Checks('feedback')
ok = C.ok


async def enter(pg, url=URL):
    await pg.goto(url, wait_until='domcontentloaded'); await pg.wait_for_timeout(600)
    await pg.click('[data-act="obRole"][data-role="researcher"]'); await pg.wait_for_timeout(200)
    await pg.click('[data-act="obDemo"]'); await pg.wait_for_timeout(1300)
    await pg.evaluate("closeAllSheets(); hideToast(); scrollTo(0,0)"); await pg.wait_for_timeout(250)


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        errs = []
        ctx = await new_context(b, locale='ar', is_mobile=True, has_touch=True)
        sent, mode = [], {'r': '{"ok":true,"id":"abc"}'}

        async def gas(route):
            if route.request.method == 'POST':
                try: sent.append(json.loads(route.request.post_data or '{}'))
                except Exception: sent.append({})
            await route.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'}, body=mode['r'] if route.request.method == 'POST' else '{"ok":true,"totals":{}}')
        await ctx.route('https://script.google.com/**', gas)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await enter(pg)
        # سطر ثابت في آخر «اليوم»
        r = await pg.evaluate("(()=>{const l=document.querySelector('#app .fb-line'); const all=[...document.querySelectorAll('#app .dayhero ~ *, #app > *')]; return [!!l, l && l.textContent.includes('اكتب ملاحظتك'), l && !l.nextElementSibling]})()")
        ok('a quiet feedback line closes the Today screen', r == [True, True, True], r)
        # الحقيبة
        await pg.evaluate("A.tkOpen()"); await pg.wait_for_timeout(300)
        ok('toolkit opens with a feedback row at the top', await pg.evaluate("(()=>{const o=[...document.querySelectorAll('.overlay.open')].pop(); const f=o&&o.querySelector('[data-act=feedback]'); return !!f && f.textContent.includes('اقترح')})()"))
        await pg.evaluate("closeAllSheets()"); await pg.wait_for_timeout(200)
        # المسودة لا تضيع
        await pg.click('#app .fb-line'); await pg.wait_for_timeout(300)
        ok('the message box comes first and is focused', await pg.evaluate("document.activeElement && document.activeElement.id==='fbText'"))
        await pg.type('#fbText', 'الزر لا يظهر'); await pg.wait_for_timeout(100)
        await pg.evaluate("closeAllSheets()"); await pg.wait_for_timeout(250)
        await pg.click('#app .fb-line'); await pg.wait_for_timeout(300)
        ok('an unsent note is kept when the sheet closes', await pg.evaluate("[...document.querySelectorAll('#fbText')].pop().value") == 'الزر لا يظهر')
        # إرسال مؤكَّد
        snap = await pg.evaluate("localStorage.getItem(STORAGE_KEY)")
        await pg.click('[data-act="sendFeedback"]'); await pg.wait_for_timeout(700)
        t = await pg.evaluate("document.querySelector('#toastMsg').textContent")
        m = sent[-1] if sent else {}
        ok('send confirmed by the server before saying it arrived', 'وصلت ملاحظتك' in t and m.get('t') == 'fb' and m.get('text') == 'الزر لا يظهر', [t, m])
        ok('nothing from the research travels with the note', set(m.keys()) <= {'t', 'type', 'text', 'contact', 'v', 'dev', 'role', 'tz'} and 'ضوابط' not in json.dumps(m, ensure_ascii=False), m)
        ok('draft cleared after sending', await pg.evaluate("localStorage.getItem(FB_DR)") is None)
        # الخادم يرفض: تُحفظ وتُرسل لاحقًا، ولا يقال «وصلت»
        mode['r'] = '{"ok":false,"err":"limit"}'
        await pg.evaluate("hideToast(); localStorage.removeItem(HQQ); A.feedback()"); await pg.wait_for_timeout(300)
        await pg.fill('#fbText', 'ملاحظة ثانية'); await pg.click('[data-act="sendFeedback"]'); await pg.wait_for_timeout(700)
        t = await pg.evaluate("document.querySelector('#toastMsg').textContent")
        q = await pg.evaluate("JSON.parse(localStorage.getItem(HQQ)||'[]').map(x=>x.text)")
        ok('a refused note is queued, not claimed as arrived', 'وصلت' not in t and 'حُفظت' in t and q == ['ملاحظة ثانية'], [t, q])
        mode['r'] = '{"ok":true}'
        # دعوة واحدة في اليوم الثالث من العمل الفعلي، لا تتكرر
        await pg.evaluate("""(()=>{const p=activeProject(); p.demo=false; delete state.ui.fbInv; p.log=p.log.filter(e=>!(e.written>0||e.read>0)); [0,1,2].forEach(i=>p.log.push({date:addDays(today(),-i),written:1,read:0})); render();})()""")
        ok('one invitation appears after three working days', await pg.evaluate("!!document.querySelector('.fb-inv')"))
        await pg.click('[data-act="fbInvNo"]'); await pg.wait_for_timeout(200)
        await pg.evaluate("render()")
        ok('declining removes it for good, the quiet line stays', await pg.evaluate("[!!document.querySelector('.fb-inv'), !!document.querySelector('#app .fb-line'), state.ui.fbInv]") == [False, True, 1])
        await pg.evaluate("(()=>{const p=activeProject(); p.log=p.log.slice(0,-3); p.demo=true; render();})()")
        ok('viewing and sending do not touch the research data', await pg.evaluate("JSON.parse(localStorage.getItem(STORAGE_KEY)).projects.length") == json.loads(snap)['projects'].__len__())
        # وضع بلا مشتتات: لا سطر ولا دعوة
        await pg.screenshot(path=out('fb-phone.png'), full_page=True)
        await ctx.close()

        # الحاسوب: زر في الشريط الجانبي، ورابط ?do=feedback
        ctx = await new_context(b, locale='ar', viewport={'width': 1366, 'height': 768})
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await enter(pg)
        r = await pg.evaluate("[...document.querySelectorAll('#topActions .dk-l')].filter(e=>e.offsetWidth>0).map(e=>e.textContent)")
        ok('laptop sidebar has «أرسل ملاحظة»', 'أرسل ملاحظة' in r, r)
        await pg.evaluate("dfEnter()"); await pg.wait_for_timeout(300)
        ok('no feedback line inside the no-distraction mode', await pg.evaluate("!document.querySelector('#app .fb-line')"))
        await pg.evaluate("dfExit()"); await pg.wait_for_timeout(200)
        await pg.goto(URL + '?do=feedback', wait_until='domcontentloaded'); await pg.wait_for_timeout(1500)
        ok('?do=feedback opens the note sheet', await pg.evaluate("!!document.querySelector('.overlay.open #fbText')"))
        await pg.screenshot(path=out('fb-desk.png'))
        await ctx.close()

        # زائر جديد يفتح رابط الملاحظات قبل أي إعداد
        ctx = await new_context(b, locale='ar', is_mobile=True, has_touch=True)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL + '?do=feedback', wait_until='domcontentloaded'); await pg.wait_for_timeout(1500)
        ok('a new visitor can send a note straight from the link', await pg.evaluate("!!document.querySelector('.overlay.open #fbText')"))
        await pg.screenshot(path=out('fb-newvisitor.png'))
        await ctx.close()

        # المشرف: السطر نفسه في آخر صفحته
        ctx = await new_context(b, locale='ar', is_mobile=True, has_touch=True)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL, wait_until='domcontentloaded'); await pg.wait_for_timeout(600)
        await pg.click('[data-act="obRole"][data-role="supervisor"]'); await pg.wait_for_timeout(300)
        if await pg.evaluate("!!document.querySelector('[data-act=obDemo]')"):
            await pg.click('[data-act="obDemo"]'); await pg.wait_for_timeout(1300)
        await pg.evaluate("closeAllSheets(); hideToast()"); await pg.wait_for_timeout(300)
        ok('supervisor home ends with the same line', await pg.evaluate("!!document.querySelector('#app .fb-line')"))
        await ctx.close()
        ok('no page errors', not errs, errs)
        await b.close()
    return C.finish()


if __name__ == '__main__':
    run(main)
