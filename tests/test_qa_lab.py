"""الفحص الشامل عبر مختبر الجودة داخل التطبيق (A.qaRunAll).

يفشل إن كانت أي نتيجة st == 'fail'، أو ظهرت أخطاء صفحة، أو لم يكتمل التشغيل في المهلة،
أو تغيّرت بيانات المستخدم الحقيقية أثناء المختبر.
المفتاح أدناه وهمي عمدًا ولا يصل إلى أي خدمة (كل الطلبات الخارجية محجوبة).
"""
import os

from playwright.async_api import async_playwright

from common import URL, Checks, new_context, out, run, watch_errors

FAKE_KEY = 'testkey1234567890ab'  # وهمي
MAX_SECS = int(os.environ.get('QA_MAX_SECS', '240'))


async def main():
    C = Checks('qa_lab')
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await new_context(b, device_scale_factor=2)
        pg = await ctx.new_page()
        errs = []
        watch_errors(pg, errs)
        await pg.goto(URL, wait_until='domcontentloaded')
        await pg.evaluate("localStorage.clear(); localStorage.setItem('masar_install_dismissed_at', String(Date.now())); localStorage.setItem('masar_guide_seen','1')")
        await pg.reload(wait_until='domcontentloaded'); await pg.wait_for_timeout(600)
        await pg.click('[data-role=researcher]'); await pg.click('[data-act=obDemo]'); await pg.wait_for_timeout(3500)
        await pg.evaluate("(k) => { localStorage.setItem(HQK, k); render(); }", FAKE_KEY); await pg.wait_for_timeout(500)
        real = await pg.evaluate("localStorage.getItem(STORAGE_KEY)")
        await pg.evaluate("A.qaOpen()"); await pg.wait_for_timeout(500); await pg.screenshot(path=out('qa-0.png'))
        await pg.evaluate("A.qaRunAll()"); await pg.wait_for_timeout(2500); await pg.screenshot(path=out('qa-run.png'))
        secs, done = 0, False
        for secs in range(MAX_SECS):
            if not await pg.evaluate("QX.running"):
                done = True
                break
            await pg.wait_for_timeout(1000)
        print('secs', secs)
        C.ok(f'QA run finished within {MAX_SECS}s', done)
        o = await pg.evaluate("JSON.parse(localStorage.getItem('masar_qa_v1'))")
        results = ((o or {}).get('last') or {}).get('results') or []
        C.ok('QA run produced results', len(results) > 0, len(results))
        counts = {}
        for r in results:
            st = r.get('st')
            counts[st] = counts.get(st, 0) + 1
            bad = [c for c in r.get('checks', []) if not c.get('ok')]
            detail = ' ; '.join(f"{c.get('label')}: {c.get('a')} (exp {c.get('e')})" for c in bad)[:300]
            skip = ('SKIP:' + r['skip'][:60]) if r.get('skip') else ''
            print(r.get('id'), st, r.get('ms'), r.get('err', ''), '|', detail, skip)
            if st == 'fail':
                C.ok(f"QA item {r.get('id')}", False, (r.get('err') or '') + ' ' + detail)
        print('status counts', counts)
        C.ok('no QA item failed', counts.get('fail', 0) == 0, counts)
        try:
            print('ready', await pg.evaluate("qaReady(qaGet().last, qaGet()).t"))
        except Exception as e:  # معلومة فقط
            print('ready: n/a', e)
        C.ok('real data unchanged by the lab', real == await pg.evaluate("localStorage.getItem(STORAGE_KEY)"))
        print('stray', await pg.evaluate("Object.keys(localStorage).filter(k=>!k.startsWith('masarlab:')).join(',')"))
        await pg.evaluate("document.querySelector('#qaBody')?.scrollTo?.(0,0)"); await pg.wait_for_timeout(300)
        await pg.screenshot(path=out('qa-1.png'))
        C.ok('no page errors', not errs, errs[:5])
        await b.close()
    return C.finish()


if __name__ == '__main__':
    run(main)
