"""توجه «الطريق» في «اليوم»: الزجاجة في الشاشة الأولى، وتحتها خط واحد إلى التسليم بمحطات من بيانات الباحث،
والرأس يقول ما بقي على التسليم، والدليل أيقونة هادئة، والميكروفون يسكن طرف الشريط السفلي فلا يغطي النص.
لا يُخترع موعد، ولا تتغير البيانات بمجرد العرض."""
from playwright.async_api import async_playwright

from common import URL, Checks, new_context, out, run

C = Checks('road')
ok = C.ok


async def enter(pg):
    await pg.goto(URL, wait_until='domcontentloaded'); await pg.wait_for_timeout(600)
    await pg.click('[data-act="obRole"][data-role="researcher"]'); await pg.wait_for_timeout(200)
    await pg.click('[data-act="obDemo"]'); await pg.wait_for_timeout(1300)
    await pg.evaluate("closeAllSheets(); hideToast(); scrollTo(0,0)"); await pg.wait_for_timeout(250)


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        errs = []
        ctx = await new_context(b, locale='ar', is_mobile=True, has_touch=True)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await enter(pg)
        r = await pg.evaluate("(()=>{const o=document.querySelector('#orb'); const r=o&&o.getBoundingClientRect(); return r? r.top < innerHeight && r.bottom > 0 : false})()")
        ok('glass is on the first phone screen', r)
        r = await pg.evaluate("[...document.querySelectorAll('.dayhero > *, .dayhero > .dh-side > *')].map(e=>e.className.split(' ')[0])")
        ok('order: greeting, glass, actions, road, my day, next step', r.index('greet') < r.index('orb-wrap') < r.index('core-acts') < r.index('road') < r.index('myday') < r.index('dh-next'), r)
        snap = await pg.evaluate("localStorage.getItem(STORAGE_KEY)")
        st = await pg.evaluate("""(()=>{const p=activeProject(), c=calc(p);
          const want=roadStations(p,c).map(x=>x.due);
          const sorted=[...want].sort();
          const li=[...document.querySelectorAll('.road .rd-st:not(.rd-end):not(.rd-more):not(.rd-empty)')];
          return {n:li.length, want:want.length, sorted: JSON.stringify(want)===JSON.stringify(sorted),
            end: document.querySelector('.road .rd-end .rd-t')?.textContent, past: document.querySelector('.road .rd-past')?.textContent,
            more: document.querySelector('.road .rd-more')?.textContent||'', fromData: roadStations(p,c).every(x=>p.milestones.some(m=>m.due===x.due)||p.stages.some(s=>s.end===x.due)||x.text==='تقريرك لمشرفك'||x.text==='موعدك الشخصي')}})()""")
        ok('stations come from the plan, sorted by date, at most four shown', st['n'] == min(4, st['want']) and st['sorted'] and st['fromData'], st)
        ok('road ends at submission', st['end'] == 'التسليم', st)
        ok('extra stations are counted, not hidden', (st['want'] <= 4) or ('في الخطة' in st['more']), st)
        ok('rendering does not change saved data', await pg.evaluate("localStorage.getItem(STORAGE_KEY)") == snap)
        r = await pg.evaluate("document.querySelector('#brandSub').textContent")
        ok('header says what is left, untruncated', r.startswith('بقي') and 'التسليم' in r and await pg.evaluate("(e=>e.scrollWidth<=e.clientWidth)(document.querySelector('#brandSub'))"), r)
        r = await pg.evaluate("(()=>{const g=document.querySelector('.topbar .guide-btn'); if(!g) return 'none'; const s=getComputedStyle(g); return [g.getBoundingClientRect().width, s.backgroundImage, g.getAttribute('aria-label')]})()")
        ok('guide is a quiet labelled icon on the phone', r == 'none' or (r[0] <= 44 and r[1] == 'none' and r[2] == 'دليل الاستخدام'), r)
        r = await pg.evaluate("""(()=>{const f=document.querySelector('#micFab'), n=document.querySelector('#navMob'); const a=f.getBoundingClientRect(), b=n.getBoundingClientRect();
          return {dock: document.body.classList.contains('mic-dock'), apart: a.right <= b.left + 1, level: Math.abs((a.top+a.bottom)/2 - (b.top+b.bottom)/2) < 4}})()""")
        ok('mic sits at the nav bar edge, level with it and not over it', r['dock'] and r['apart'] and r['level'], r)
        tabs = await pg.evaluate("[...document.querySelectorAll('#navMob button span')].every(s=>s.scrollWidth<=s.clientWidth+1)")
        ok('nav labels still fit beside the mic', tabs)
        # الحركة: تسجيل الورد يملأ نقطة اليوم
        r0 = await pg.evaluate("getComputedStyle(document.querySelector('.road .rd-now')).getPropertyValue('--w').trim()")
        await pg.evaluate("(()=>{const p=activeProject(); const c=calc(p); p.log.push({date:today(), written:c.quotaW||1, read:0}); save(); render();})()")
        await pg.wait_for_timeout(500)
        r1 = await pg.evaluate("getComputedStyle(document.querySelector('.road .rd-now')).getPropertyValue('--w').trim()")
        now = await pg.evaluate("document.querySelector('.road .rd-now .rd-d').textContent")
        ok('logging the daily pages fills the today point', r0 == '0%' and r1 == '100%' and 'تمّ' in now, [r0, r1, now])
        # محطة تفتح ما يخصها
        await pg.click('.road .rd-st:not(.rd-end) button'); await pg.wait_for_timeout(300)
        ok('a station opens its own editor', await pg.evaluate("!!document.querySelector('.overlay.open')"))
        await pg.evaluate("closeAllSheets()"); await pg.wait_for_timeout(200)
        await pg.screenshot(path=out('road-phone.png'))
        # خطة بلا مواعيد: يقال ذلك صراحة
        await pg.evaluate("(()=>{const p=activeProject(); p.__m=p.milestones; p.__s=p.stages; p.__c=p.cadence; p.milestones=[]; p.stages=[]; p.cadence=0; render();})()")
        r = await pg.evaluate("[document.querySelector('.road .rd-empty')?.textContent||'', document.querySelectorAll('.road .rd-st').length]")
        ok('empty plan says so instead of inventing dates', 'لا محطات بمواعيد بعد' in r[0] and r[1] == 2, r)
        await pg.evaluate("(()=>{const p=activeProject(); p.milestones=p.__m; p.stages=p.__s; p.cadence=p.__c; delete p.__m; delete p.__s; delete p.__c; render();})()")
        # الوضع الداكن
        await pg.evaluate("state.theme='dark'; applyTheme(); render()"); await pg.wait_for_timeout(200)
        await pg.screenshot(path=out('road-phone-dark.png'))
        await pg.evaluate("state.theme='light'; applyTheme(); render()")
        await ctx.close()

        # الحاسوب: الطريق ويومي في العمود الجانبي، والزجاجة في الشاشة الأولى
        ctx = await new_context(b, locale='ar', viewport={'width': 1366, 'height': 768})
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await enter(pg)
        r = await pg.evaluate("""(()=>{const s=document.querySelector('.dh-side').getBoundingClientRect(), o=document.querySelector('#orb').getBoundingClientRect(), g=document.querySelector('.greet').getBoundingClientRect();
          return {side_left: s.right < g.left, glass: o.bottom < innerHeight, mic: !document.body.classList.contains('mic-dock')}})()""")
        ok('laptop: road and my day beside the glass, glass on first screen, mic not docked', all(r.values()), r)
        await pg.screenshot(path=out('road-desk.png'))
        await ctx.close()

        # iPad: لا يتغير الشريط، والطريق تحت الزجاجة
        ctx = await new_context(b, locale='ar', viewport={'width': 820, 'height': 1180}, is_mobile=True, has_touch=True)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await enter(pg)
        r = await pg.evaluate("[document.body.classList.contains('mic-dock'), document.querySelector('.road').getBoundingClientRect().top > document.querySelector('#orb').getBoundingClientRect().bottom]")
        ok('iPad: mic not docked, road under the glass', r == [False, True], r)
        await pg.screenshot(path=out('road-ipad.png'))
        await ctx.close()

        # الإنجليزية: النصوص الجديدة مترجمة، والاتجاه من اليسار
        ctx = await new_context(b, locale='en', is_mobile=True, has_touch=True)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await ctx.add_init_script("try{localStorage.setItem('masar_lang','en')}catch(e){}")
        await pg.goto(URL, wait_until='domcontentloaded'); await pg.wait_for_timeout(1200)
        await pg.click('[data-act="obRole"][data-role="researcher"]'); await pg.wait_for_timeout(200)
        await pg.click('[data-act="obDemo"]'); await pg.wait_for_timeout(1500)
        await pg.evaluate("closeAllSheets(); hideToast(); scrollTo(0,0)"); await pg.wait_for_timeout(300)
        r = await pg.evaluate("(()=>{const c=document.querySelector('.road').cloneNode(true); c.querySelectorAll('[data-act=editMs] .rd-t').forEach(e=>e.remove()); document.body.appendChild(c); const t=c.innerText; c.remove(); return [document.documentElement.dir, t, document.querySelector('#brandSub').textContent]})()")
        arabic = any('\u0621' <= ch <= '\u064A' for ch in (r[1] + r[2]).replace('مَسار', ''))
        ok('English: road and header translated (task titles are the researcher\'s own text), left to right', r[0] == 'ltr' and not arabic, r)
        await pg.screenshot(path=out('road-en.png'))
        await ctx.close()
        ok('no page errors', not errs, errs)
        await b.close()
    return C.finish()


if __name__ == '__main__':
    run(main)
