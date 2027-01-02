"""ما أُخذ من Readwise: «جذاذات مبحثك» (مراجعة يومية صغيرة من المبحث الذي يُكتب)، وعلامة «استُعملت في الكتابة»،
والبحث العربي المتسامح، وحالة القراءة وموضع التوقف لكل مصدر. لا عدّاد أيام، ولا تغيير لنص الباحث."""
import json

from playwright.async_api import async_playwright

from common import URL, Checks, new_context, out, run

C = Checks('readwise_ideas')
ok = C.ok


async def enter(pg):
    await pg.goto(URL, wait_until='domcontentloaded'); await pg.wait_for_timeout(600)
    await pg.click('[data-act="obRole"][data-role="researcher"]'); await pg.wait_for_timeout(200)
    await pg.click('[data-act="obDemo"]'); await pg.wait_for_timeout(1300)
    await pg.evaluate("closeAllSheets(); hideToast(); scrollTo(0,0)"); await pg.wait_for_timeout(250)

SEED = """(()=>{const p=activeProject(); const ch=p.chapters.find(c=>c.level!=='باب'); p.chapters.forEach(c=>{ if(c.status==='قيد الكتابة') c.status='لم يبدأ'; }); ch.status='قيد الكتابة';
  const mk=(t,i)=>({id:'jr'+i, category:'نقل حرفي', text:t, source:'', sourceId:'', location:'ص'+(10+i), chapterIds:[ch.id], createdAt:Date.now()-(10-i)*864e5, voice:[], note:''});
  const T=['الإِيمَانُ قَوْلٌ وَعَمَلٌ يَزِيدُ وَيَنْقُصُ','مسألة الأسماء والأحكام عند السلف','الصفات تثبت بلا تمثيل','القدر سر الله في خلقه','التوحيد أول واجب على المكلف','النبوة اصطفاء لا اكتساب'];
  T.forEach((t,i)=>p.juthadat.push(mk(t,i))); delete state.ui.jr; save(); render(); return ch.id;})()"""


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        errs = []
        ctx = await new_context(b, locale='ar', is_mobile=True, has_touch=True)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await enter(pg)
        cid = await pg.evaluate(SEED); await pg.wait_for_timeout(300)
        texts0 = await pg.evaluate("activeProject().juthadat.map(j=>j.text)")
        # ——— جذاذات مبحثك ———
        r = await pg.evaluate("[...document.querySelectorAll('.jrev .jr-i')].map(e=>e.dataset.jr)")
        ok('three notes from the section being written, oldest shown first', len(r) == 3 and r == ['jr0', 'jr1', 'jr2'], r)
        await pg.evaluate("render()"); r2 = await pg.evaluate("[...document.querySelectorAll('.jrev .jr-i')].map(e=>e.dataset.jr)")
        ok('the day\'s set stays put across renders', r2 == r, r2)
        hd = await pg.locator('.jrev .jr-h small').inner_text()
        ok('header names the section and how many were used', 'استعملت منها ٠ من' in hd, hd)
        await pg.click('[data-jr="jr0"] [data-act="jrUse"]'); await pg.wait_for_timeout(250)
        u = await pg.evaluate("[!!activeProject().juthadat.find(j=>j.id==='jr0').used, [...document.querySelectorAll('.jrev .jr-i')].map(e=>e.dataset.jr), document.querySelector('.jrev .jr-h small').textContent]")
        ok('«استعملتها» marks it, removes it from today, updates the count', u[0] and 'jr0' not in u[1] and 'استعملت منها ١ من' in u[2], u)
        await pg.click('#toastAct'); await pg.wait_for_timeout(250)
        ok('undo restores it', not await pg.evaluate("activeProject().juthadat.find(j=>j.id==='jr0').used"))
        await pg.click('[data-jr="jr1"] [data-act="jrLater"]'); await pg.wait_for_timeout(200)
        ok('«أخّرها» brings it back in three days', await pg.evaluate("activeProject().juthadat.find(j=>j.id==='jr1').rvAt===addDays(today(),3)"))
        await pg.click('[data-jr="jr2"] [data-act="jrHide"]'); await pg.wait_for_timeout(200)
        hid = await pg.evaluate(f"[activeProject().juthadat.find(j=>j.id==='jr2').rvHide, activeProject().juthadat.find(j=>j.id==='jr2').chapterIds]")
        ok('«ليست لهذا المبحث» hides it from the review but leaves it in its section', hid[0] == [cid] and cid in hid[1], hid)
        await pg.evaluate("activeProject().juthadat.find(j=>j.id==='jr0').used=Date.now(); save(); render()")
        more = await pg.evaluate("(document.querySelector('.jrev [data-act=jrMore]')||{}).textContent||''")
        ok('when today\'s set is done it says so and offers more on request only', 'أخرى' in more and 'أتممت جذاذات اليوم' in await pg.locator('.jrev').inner_text(), more)
        await pg.click('.jrev [data-act="jrMore"]'); await pg.wait_for_timeout(200)
        m = await pg.evaluate("[...document.querySelectorAll('.jrev .jr-i')].map(e=>e.dataset.jr)")
        ok('«اعرض أخرى» brings the next ones', len(m) >= 1 and not set(m) & {'jr0', 'jr1', 'jr2'}, m)
        await pg.evaluate("state.ui.jr.d=addDays(today(),-1); save(); render()")
        nd = await pg.evaluate("[...document.querySelectorAll('.jrev .jr-i')].map(e=>e.dataset.jr)")
        ok('a new day picks a fresh set, least recently shown first', len(nd) >= 1 and 'jr0' not in nd and 'jr1' not in nd and 'jr2' not in nd, nd)
        await pg.click('.jrev [data-act="jrFold"]'); await pg.wait_for_timeout(200)
        ok('fold for today leaves only the header', await pg.locator('.jrev .jr-i').count() == 0 and await pg.locator('.jrev.jr-fold').count() == 1)
        await pg.click('.jrev [data-act="jrFold"]'); await pg.wait_for_timeout(200)
        await pg.screenshot(path=out('jr-phone.png'), full_page=True)
        # لوحة الجذاذة والمبحث
        await pg.evaluate("dashOpen('j','jr0')"); await pg.wait_for_timeout(300)
        ok('note dashboard timeline shows «استُعملت في الكتابة»', 'استُعملت في الكتابة' in await pg.locator('.dc-tl').inner_text())
        await pg.evaluate(f"closeAllSheets(); dashOpen('c','{cid}')"); await pg.wait_for_timeout(300)
        ok('section dashboard counts the used notes', 'استُعمل منها' in await pg.locator('.ds.ds5').inner_text())
        await pg.evaluate("closeAllSheets()")
        # الإعداد والوضع بلا مشتتات
        await pg.evaluate("state.settings.jrOff=true; render()")
        ok('can be switched off', await pg.locator('.jrev').count() == 0)
        await pg.evaluate("state.settings.jrOff=false; render()")
        # ——— البحث العربي المتسامح ———
        await pg.evaluate("state.ui.tab='juth'; state.ui.jch=''; state.ui.jcat='الكل'; render()"); await pg.wait_for_timeout(200)
        async def hits(q):
            await pg.evaluate(f"state.ui.jq={json.dumps(q)}; render()"); await pg.wait_for_timeout(120)
            return await pg.evaluate("document.querySelectorAll('[data-act=\"jOpen\"], .jcard, .juth-row, [data-jid]').length")
        base = await pg.evaluate("(()=>{state.ui.jq=''; render(); return 0})()")
        h1 = await pg.evaluate("(q=>{const f=arFold(q).trim(); return activeProject().juthadat.filter(j=>arFold(plainInline(j.text)).includes(f)).map(j=>j.id)})('الايمان قول')")
        h2 = await pg.evaluate("(q=>{const f=arFold(q).trim(); return activeProject().juthadat.filter(j=>arFold(plainInline(j.text)).includes(f)).map(j=>j.id)})('مساله الاسماء')")
        h3 = await pg.evaluate("(q=>{const f=arFold(q).trim(); return activeProject().juthadat.filter(j=>arFold(plainInline(j.text)).includes(f)).map(j=>j.id)})('النُّبُوَّةُ')")
        ok('search ignores vowel marks (الايمان قول finds «الإِيمَانُ قَوْلٌ»)', h1 == ['jr0'], h1)
        ok('search ignores hamza forms and ta marbuta (مساله الاسماء)', h2 == ['jr1'], h2)
        ok('a vowelled query finds the plain text', h3 == ['jr5'], h3)
        await pg.evaluate("state.ui.jq='الايمان قول'; render()"); await pg.wait_for_timeout(150)
        ok('the juthadat screen shows the match', 'الإِيمَانُ' in await pg.locator('#app').inner_text())
        await pg.evaluate("state.ui.jq=''; state.ui.tab='today'; render()")
        # ——— حالة القراءة وموضع التوقف ———
        sid = await pg.evaluate("(()=>{state.sources.push({id:'s1',title:'شرح العقيدة الطحاوية',author:'ابن أبي العز',editor:'',publisher:'',place:'',edition:'',year:'',death:''}); for(let i=2;i<=6;i++) state.sources.push({id:'s'+i,title:'كتاب '+i,author:'',editor:'',publisher:'',place:'',edition:'',year:'',death:''}); save(); return 's1'})()")
        await pg.evaluate("A.srcList()"); await pg.wait_for_timeout(300)
        ok('each source in «مصادري» has a reading-status chip', await pg.locator('.rs-chip[data-id="s1"]').count() == 1)
        await pg.click('.rs-chip[data-id="s1"]'); await pg.wait_for_timeout(300)
        await pg.click('#rsSt [data-v="now"]'); await pg.fill('#rsPos', 'ج١ ص١٢٠'); await pg.click('[data-act="rsSave"]'); await pg.wait_for_timeout(300)
        chip = await pg.locator('.rs-chip[data-id="s1"]').inner_text()
        ok('status and stopping point saved, the chip says so', 'أقرؤه الآن' in chip and 'ج١ ص١٢٠' in chip, chip)
        await pg.evaluate("closeAllSheets(); render()"); await pg.wait_for_timeout(200)
        rd = await pg.locator('.reads').inner_text()
        ok('Today shows «أقرؤه الآن» with where you stopped', 'شرح العقيدة الطحاوية' in rd and 'وقفت عند ج١ ص١٢٠' in rd, rd)
        await pg.evaluate("['s2','s3','s4','s5'].forEach(i=>{const s=state.sources.find(x=>x.id===i); s.rs='now';}); save()")
        await pg.evaluate("A.rsOpen({id:'s6'})"); await pg.wait_for_timeout(200)
        await pg.click('#rsSt [data-v="now"]'); await pg.click('[data-act="rsSave"]'); await pg.wait_for_timeout(200)
        t = await pg.evaluate("document.querySelector('#toastMsg').textContent")
        ok('at most five open readings', 'أولًا' in t and (await pg.evaluate("state.sources.find(x=>x.id==='s6').rs") or '') == '', t)
        await pg.evaluate("closeAllSheets()")
        await pg.reload(wait_until='domcontentloaded'); await pg.wait_for_timeout(1500)
        kept = await pg.evaluate("[state.sources.find(x=>x.id==='s1').rs, state.sources.find(x=>x.id==='s1').rpos, !!activeProject().juthadat.find(j=>j.id==='jr1').rvAt]")
        ok('everything survives a reload (kept through the data migration)', kept == ['now', 'ج١ ص١٢٠', True], kept)
        texts1 = await pg.evaluate("activeProject().juthadat.map(j=>j.text)")
        ok('the researcher\'s text is never changed', texts0 == texts1)
        await pg.evaluate("closeAllSheets(); hideToast(); scrollTo(0,0)")
        await pg.screenshot(path=out('jr-reads.png'))
        await ctx.close()

        # الحاسوب، و«بلا مشتتات»، والإنجليزية
        ctx = await new_context(b, locale='ar', viewport={'width': 1366, 'height': 800})
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await enter(pg); await pg.evaluate(SEED); await pg.wait_for_timeout(300)
        ok('laptop: the review sits in the main column', await pg.evaluate("(()=>{const a=document.querySelector('.jrev').getBoundingClientRect(), s=document.querySelector('.dh-side').getBoundingClientRect(); return a.right > s.right})()"))
        await pg.screenshot(path=out('jr-desk.png'))
        await pg.evaluate("dfEnter()"); await pg.wait_for_timeout(300)
        ok('not shown inside «بلا مشتتات» (its pledge stays true)', await pg.locator('.jrev').count() == 0)
        await ctx.close()
        ctx = await new_context(b, locale='en', is_mobile=True, has_touch=True)
        await ctx.add_init_script("try{localStorage.setItem('masar_lang','en')}catch(e){}")
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL, wait_until='domcontentloaded'); await pg.wait_for_timeout(1200)
        await pg.click('[data-act="obRole"][data-role="researcher"]'); await pg.wait_for_timeout(200)
        await pg.click('[data-act="obDemo"]'); await pg.wait_for_timeout(1500)
        await pg.evaluate("closeAllSheets()"); await pg.evaluate(SEED); await pg.wait_for_timeout(500)
        t = await pg.evaluate("(()=>{const c=document.querySelector('.jrev').cloneNode(true); c.querySelectorAll('.jr-t, .jr-c, .jr-h small').forEach(e=>e.remove()); document.body.appendChild(c); const t=c.innerText; c.remove(); return t})()")
        arabic = any('\u0621' <= ch <= '\u064A' for ch in t)
        ok('English: the review is translated (note text and section title are the researcher\'s own)', not arabic, t.replace(chr(10), ' | '))
        await ctx.close()
        ok('no page errors', not errs, errs)
        await b.close()
    return C.finish()


if __name__ == '__main__':
    run(main)
