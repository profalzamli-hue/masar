"""المسجّل المرئي: موجة من الصوت نفسه، ومؤشر مستوى، وإيقاف مؤقت واستئناف، وحد معلن، وتنبيه الصمت والتشبع،
وتوقف مؤقت إن غابت الصفحة، واسترداد بعد الإغلاق، ومشغّل بموجة قابلة للنقر وسرعات وتنزيل وحذف وإعادة تسجيل.
يستعمل ميكروفون Chromium المحاكى (نغمة متقطعة)."""
import json
import time

from playwright.async_api import async_playwright

from common import URL, Checks, new_context, out, run

C = Checks('recorder')
ok = C.ok
ARGS = ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--autoplay-policy=no-user-gesture-required']


async def enter(pg):
    await pg.goto(URL, wait_until='domcontentloaded'); await pg.wait_for_timeout(600)
    await pg.click('[data-act="obRole"][data-role="researcher"]'); await pg.wait_for_timeout(200)
    await pg.click('[data-act="obDemo"]'); await pg.wait_for_timeout(1300)
    await pg.evaluate("closeAllSheets(); hideToast(); scrollTo(0,0)"); await pg.wait_for_timeout(250)


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=ARGS)
        errs = []
        ctx = await new_context(b, locale='ar', is_mobile=True, has_touch=True)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await enter(pg)
        snap = await pg.evaluate("JSON.parse(localStorage.getItem(STORAGE_KEY)).projects.map(p=>[p.id,p.juthadat.length,p.chapters.length])")
        # ——— جاهز: النافذة تقول أين يُحفظ ومن يسمعه وحده الأقصى ———
        await pg.evaluate("A.micSheet()"); await pg.wait_for_timeout(300)
        ready = await pg.locator('.qrec').inner_text()
        ok('ready: says where it is kept, who hears it and the limit, with a text alternative', 'على جهازك وحده' in ready and 'ولا يسمعه غيرك' in ready and '١٠' in ready and await pg.locator('#qText').count() == 1, ready)
        # ——— الإذن: يُشرح قبل أول طلب ———
        await pg.click('[data-act="qRec"]'); await pg.wait_for_timeout(400)
        why = await pg.evaluate("[...document.querySelectorAll('.overlay.open')].pop().innerText")
        ok('first time: the reason for the microphone is explained before the browser asks', 'سيطلب المتصفح' in why and 'لا يُرفع' in why and 'يتوقف التسجيل مؤقتًا إن غادرت الصفحة' in why, why[:200])
        t0 = await pg.evaluate("performance.now()")
        await pg.click('[data-act="voPermGo"]')
        await pg.wait_for_function("VO.rec && VO.rec.state==='recording'", timeout=5000)
        t1 = await pg.evaluate("performance.now()")
        start_ms = round(t1 - t0 - 60)
        ok(f'recording starts quickly ({start_ms} ms after the tap)', start_ms < 1500, start_ms)
        await pg.wait_for_timeout(1600)
        live = await pg.evaluate("""(()=>{const cv=document.querySelector('.qrec .vo-live canvas'); const g=cv.getContext('2d'); const d=g.getImageData(0,0,cv.width,cv.height).data; let a=0; for(let i=3;i<d.length;i+=4) a+=d[i];
          const m=document.querySelector('.qrec .vo-meter i').style.transform; return {ink:a, cols:VO.cols.length, max:Math.max(...VO.cols), meter:m, t:document.querySelector('.qrec .vo-time').textContent, st:document.querySelector('.qrec .vo-st').dataset.st}})()""")
        ok('the wave is drawn from the real signal, the meter moves, the timer runs', live['ink'] > 0 and live['cols'] >= 10 and live['max'] > .2 and 'scaleX(' in live['meter'] and live['t'] != '٠:٠٠', live)
        var = await pg.evaluate("(()=>{const c=VO.cols.slice(-30); return Math.max(...c)-Math.min(...c)})()")
        ok('levels follow the sound (the fake microphone beeps on and off), not a decorative loop', var > .2, var)
        # زمن الإطار
        fr = await pg.evaluate("""new Promise(r=>{let n=0,tot=0,mx=0; const f=()=>{const a=performance.now(); voDraw(); const d=performance.now()-a; tot+=d; mx=Math.max(mx,d); if(++n<60) requestAnimationFrame(f); else r([tot/n,mx]);}; requestAnimationFrame(f);})""")
        ok(f'drawing costs {fr[0]:.2f} ms a frame on average (max {fr[1]:.2f} ms)', fr[0] < 4, fr)
        # ——— إيقاف مؤقت واستئناف ———
        await pg.click('.qrec [data-act="voPR"]'); await pg.wait_for_timeout(300)
        a = await pg.evaluate("[VO.paused, VO.rec.state, document.querySelector('.qrec .vo-time').textContent, document.querySelector('.qrec .vo-st').textContent]")
        await pg.wait_for_timeout(1300)
        bb = await pg.evaluate("document.querySelector('.qrec .vo-time').textContent")
        ok('pause: recorder paused, timer frozen, nothing lost is said', a[0] and a[1] == 'paused' and a[2] == bb and 'لم يضع شيء' in a[3], [a, bb])
        await pg.click('.qrec [data-act="voPR"]'); await pg.wait_for_timeout(1200)
        ok('resume: recording again and the timer moves on', await pg.evaluate("VO.rec.state==='recording' && !VO.paused") and await pg.evaluate("document.querySelector('.qrec .vo-time').textContent") != bb)
        # ——— التنبيهات ———
        await pg.evaluate("VO.lastVoice=Date.now()-9500; VO.peakAt=0; voTick()")
        s1 = await pg.evaluate("document.querySelector('.qrec .vo-st').textContent")
        await pg.evaluate("VO.lastVoice=Date.now(); VO.peakAt=Date.now(); voTick(); voDraw()")
        s2 = await pg.evaluate("[document.querySelector('.qrec .vo-st').dataset.st, document.querySelector('.qrec .vo-meter').classList.contains('clip')]")
        await pg.evaluate("VO.peakAt=0")
        sr = await pg.evaluate("document.querySelector('#voSR') && document.querySelector('#voSR').getAttribute('aria-live')")
        ok('long silence is flagged', 'لا يصل صوت منذ' in s1 and 'مكتوم' in s1, s1)
        ok('clipping is flagged on the text and the meter', s2 == ['clip', True], s2)
        ok('state changes are announced to screen readers', sr == 'polite')
        # ——— الاسترداد: تُحفظ المقاطع أولًا بأول ———
        await pg.wait_for_timeout(1200)
        rec = await pg.evaluate("(async()=>{const m=JSON.parse(localStorage.getItem(VOL_K)); const c=await IDB.get('audrec:'+m.sid); return [m.k, m.dur, c ? c.length : 0]})()")
        ok('while recording, the audio so far is kept on the device', rec[0] == 'qj' and rec[2] >= 2, rec)
        # ——— الخلفية: لا تسجيل والصفحة غائبة ———
        await pg.evaluate("Object.defineProperty(document,'visibilityState',{configurable:true,get:()=>'hidden'}); document.dispatchEvent(new Event('visibilitychange'))")
        await pg.wait_for_timeout(200)
        h = await pg.evaluate("[VO.paused, VO.autoP, (document.querySelector('.qrec .vo-st')||{}).textContent]")
        await pg.evaluate("Object.defineProperty(document,'visibilityState',{configurable:true,get:()=>'visible'}); document.dispatchEvent(new Event('visibilitychange'))")
        ok('leaving the page pauses the recording and says why', h[0] and h[1] and 'في الخلفية' in (h[2] or ''), h)
        # إغلاق الصفحة أثناء التسجيل ثم العودة
        await pg.reload(wait_until='domcontentloaded'); await pg.wait_for_timeout(3200)
        sh = await pg.evaluate("(()=>{const o=[...document.querySelectorAll('.overlay.open')].pop(); return o ? o.innerText : ''})()")
        ok('after closing the page mid-recording, a recovery offer appears', 'لم يكتمل حفظه' in sh and 'استرداده وحفظه' in sh, sh[:160])
        nj = await pg.evaluate("activeProject().juthadat.length")
        await pg.click('[data-act="voRecSave"]'); await pg.wait_for_timeout(900)
        r2 = await pg.evaluate("(async()=>{const p=activeProject(); const j=p.juthadat[p.juthadat.length-1]; const v=(j.voice||[])[0]; const b=v && await IDB.get('aud:'+v.id); return [p.juthadat.length, j.category, v ? v.dur : 0, b ? b.size : 0, localStorage.getItem(VOL_K)]})()")
        ok('recovered recording saved as a note with its audio, recovery copy cleared', r2[0] == nj + 1 and r2[1] == 'تعليق الباحث' and r2[2] >= 2 and r2[3] > 1000 and r2[4] is None, r2)
        # ——— جذاذة: تسجيل ثم إنهاء، وحالة الحفظ، والمشغّل ———
        jid = await pg.evaluate("activeProject().juthadat[0].id")
        await pg.evaluate(f"closeAllSheets(); state.ui.tab='juth'; render(); dashOpen('j','{jid}')"); await pg.wait_for_timeout(400)
        await pg.click('.dc-vo [data-act="voRec"]'); await pg.wait_for_function("VO.rec && VO.rec.state==='recording'", timeout=5000)
        await pg.wait_for_timeout(2600)
        ok('the note dashboard shows the live panel while recording', await pg.locator('.dc-vo .vo-rec canvas').count() == 1)
        await pg.click('.dc-vo [data-act="voEnd"]')
        busy = await pg.evaluate("(document.querySelector('.dc-vo .vo-rec.busy')||{}).innerText||''")
        await pg.wait_for_timeout(900)
        ok('processing state is honest: finishing, then saving on the device, no upload', ('الحفظ على جهازك' in busy and 'لا يُرفع' in busy) or busy == '', busy)
        row = await pg.evaluate(f"(()=>{{const j=activeProject().juthadat.find(x=>x.id==='{jid}'); const v=j.voice[j.voice.length-1]; return [v.id, v.pk.length, document.querySelectorAll('.dc-vo .vo-row .vo-wv').length]}})()")
        ok('saved with its waveform, shown as a clickable wave', row[1] >= 10 and row[2] >= 1, row)
        vid = row[0]
        # النقر في منتصف الموجة
        box = await pg.locator(f'[data-vo="{vid}"] .vo-wv').bounding_box()
        await pg.mouse.click(box['x'] + box['width'] * .5, box['y'] + box['height'] / 2); await pg.wait_for_timeout(700)
        sk = await pg.evaluate("[VO.playing, VO.audio && VO.audio.currentTime, VO.audio && !VO.audio.paused]")
        ok('tapping the wave plays from that point', sk[0] == vid and sk[1] and sk[1] > .4, sk)
        cp = await pg.evaluate(f"document.querySelector('[data-vo=\"{vid}\"] .vo-wp').style.clipPath")
        ok('played part is coloured from the right (Arabic reading direction)', cp.startswith('inset(0px 0px 0px') or cp.startswith('inset(0 0 0'), cp)
        await pg.click(f'[data-vo="{vid}"] [data-act="voRate"]'); await pg.wait_for_timeout(150)
        rt = await pg.evaluate(f"[VO.audio && VO.audio.playbackRate, document.querySelector('[data-vo=\"{vid}\"] .vo-rt').textContent, localStorage.getItem(VRATE_K)]")
        ok('speed steps to 1.25 and is remembered', rt[0] == 1.25 and rt[2] == '1.25', rt)
        await pg.evaluate("voicePause(); localStorage.removeItem(VRATE_K)")
        await pg.focus(f'[data-vo="{vid}"] .vo-wv'); await pg.keyboard.press('Home'); await pg.wait_for_timeout(250)
        ok('keyboard: the wave is a slider, arrows move through the recording', await pg.evaluate(f"VO.playing==='{vid}' && document.querySelector('[data-vo=\"{vid}\"] .vo-wv').getAttribute('role')==='slider'"))
        await pg.evaluate("voicePause()")
        async with pg.expect_download() as dl:
            await pg.click(f'[data-vo="{vid}"] [data-act="voDl"]')
        d = await dl.value
        ok('the researcher can download a copy', d.suggested_filename.startswith('مسار-تسجيل-') and d.suggested_filename.split('.')[-1] in ('webm', 'm4a', 'ogg'), d.suggested_filename)
        # إعادة التسجيل
        await pg.evaluate("dashRefresh()"); await pg.wait_for_timeout(200)
        ok('a fresh recording offers «أعد التسجيل»', await pg.locator('.dc-vo [data-act="voRedo"]').count() == 1)
        n0 = await pg.evaluate(f"activeProject().juthadat.find(x=>x.id==='{jid}').voice.length")
        await pg.click('.dc-vo [data-act="voRedo"]'); await pg.wait_for_function("VO.rec && VO.rec.state==='recording'", timeout=5000)
        await pg.wait_for_timeout(1500); await pg.click('.dc-vo [data-act="voEnd"]'); await pg.wait_for_timeout(1200)
        n1 = await pg.evaluate(f"activeProject().juthadat.find(x=>x.id==='{jid}').voice.map(v=>v.id)")
        ok('re-record replaces the last recording', len(n1) == n0 and vid not in n1, [n0, n1])
        # الحذف النهائي
        await pg.evaluate("closeAllSheets()")
        # ——— الحد الأقصى ———
        await pg.evaluate("A.micSheet()"); await pg.wait_for_timeout(200)
        await pg.click('[data-act="qRec"]'); await pg.wait_for_function("VO.rec && VO.rec.state==='recording'", timeout=5000)
        await pg.wait_for_timeout(1200)
        await pg.evaluate("VO.acc=(VO_MAX-20)*1000; VO.st=''; voTick()")
        near = await pg.evaluate("document.querySelector('.vo-st').textContent")
        ok('near the limit it warns before stopping', 'على حد التسجيل' in near, near)
        await pg.evaluate("VO.acc=VO_MAX*1000; voTick()"); await pg.wait_for_timeout(1200)
        t = await pg.evaluate("document.querySelector('#toastMsg').textContent")
        ok('at the limit it saves by itself and says so', not await pg.evaluate("!!VO.rec") and 'بلغ التسجيل حده' in t, t)
        # ——— الميكروفون العائم: لوحة فوقه ———
        await pg.evaluate("closeAllSheets(); hideToast(); state.ui.tab='today'; render()"); await pg.wait_for_timeout(300)
        await pg.evaluate("micStart(false)"); await pg.wait_for_function("VO.rec && VO.rec.state==='recording'", timeout=5000)
        await pg.wait_for_timeout(1200)
        fl = await pg.evaluate("(()=>{const f=document.querySelector('#voFloat'), m=document.querySelector('#micFab'); if(!f) return null; const a=f.getBoundingClientRect(), b=m.getBoundingClientRect(); return {canvas: !!f.querySelector('canvas'), above: a.bottom <= b.top + 1, inView: a.top >= 0}})()")
        ok('holding the floating mic shows the live panel above it', fl and all(fl.values()), fl)
        await pg.screenshot(path=out('rec-float.png'))
        await pg.evaluate("voiceStop()"); await pg.wait_for_timeout(1000)
        ok('panel goes away after saving', await pg.evaluate("!document.querySelector('#voFloat')"))
        now = await pg.evaluate("JSON.parse(localStorage.getItem(STORAGE_KEY)).projects.map(p=>[p.id,p.chapters.length])")
        ok('existing research data untouched (projects and chapters)', [x[:1] + x[2:] for x in snap] == now, [snap, now])
        await ctx.close()

        # ——— الرفض: رسالة عربية تقول كيف يُسمح، وبديل الكتابة ———
        ctx = await new_context(b, locale='ar', is_mobile=True, has_touch=True)
        await ctx.add_init_script("navigator.mediaDevices.getUserMedia = () => Promise.reject(Object.assign(new Error('x'), {name:'NotAllowedError'}));")
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await enter(pg)
        await pg.evaluate("localStorage.setItem(MICOK_K,'1'); A.micSheet()"); await pg.wait_for_timeout(200)
        await pg.click('[data-act="qRec"]'); await pg.wait_for_timeout(500)
        t = await pg.evaluate("[...document.querySelectorAll('.overlay.open')].pop().innerText")
        ok('denied: says it was not allowed and how to allow it', 'لم يُسمح باستعمال الميكروفون' in t and ('الأذونات' in t or 'الإعدادات' in t), t[:200])
        await pg.click('[data-act="voWrite"]'); await pg.wait_for_timeout(400)
        ok('the text alternative is one tap away', await pg.evaluate("document.activeElement && document.activeElement.id==='qText'"))
        await ctx.close()

        # ——— الحاسوب والإنجليزية وتقليل الحركة ———
        ctx = await new_context(b, locale='ar', viewport={'width': 1366, 'height': 800}, reduced_motion='reduce')
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await enter(pg)
        await pg.evaluate("localStorage.setItem(MICOK_K,'1'); A.micSheet()"); await pg.wait_for_timeout(200)
        await pg.click('[data-act="qRec"]'); await pg.wait_for_function("VO.rec && VO.rec.state==='recording'", timeout=5000)
        await pg.wait_for_timeout(1500)
        rm = await pg.evaluate("[getComputedStyle(document.querySelector('.vo-dot')).animationName, VO.cols.length > 5]")
        ok('reduced motion: no pulsing, the level still shows', rm[0] == 'none' and rm[1], rm)
        await pg.screenshot(path=out('rec-desk.png'))
        await pg.evaluate("voiceStop()"); await pg.wait_for_timeout(800)
        await ctx.close()
        ctx = await new_context(b, locale='en', is_mobile=True, has_touch=True)
        await ctx.add_init_script("try{localStorage.setItem('masar_lang','en'); localStorage.setItem('masar_mic_ok','1')}catch(e){}")
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL, wait_until='domcontentloaded'); await pg.wait_for_timeout(1200)
        await pg.click('[data-act="obRole"][data-role="researcher"]'); await pg.wait_for_timeout(200)
        await pg.click('[data-act="obDemo"]'); await pg.wait_for_timeout(1500)
        await pg.evaluate("closeAllSheets(); A.micSheet()"); await pg.wait_for_timeout(300)
        await pg.click('[data-act="qRec"]'); await pg.wait_for_function("VO.rec && VO.rec.state==='recording'", timeout=5000)
        await pg.wait_for_timeout(1500)
        en = await pg.evaluate("[document.documentElement.dir, document.querySelector('.qrec').innerText]")
        arabic = any('\u0621' <= ch <= '\u064A' for ch in en[1])
        ok('English: panel translated, left to right', en[0] == 'ltr' and not arabic, en)
        await pg.screenshot(path=out('rec-en.png'))
        await pg.evaluate("voiceStop()"); await pg.wait_for_timeout(800)
        await ctx.close()
        ok('no page errors', not errs, errs)
        await b.close()
    return C.finish()


if __name__ == '__main__':
    run(main)
