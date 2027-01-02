"""غرفة القيادة: «أين يتوقفون» ويوم الإطلاق التجريبي، والتواجد على الجهاز.
التواجد يُحسب على الجهاز ويُرسل مرة في اليوم التالي رمزًا بلا معرّف، ولا يُعدّ المنظِّم ولا من أوقف الإحصاء،
والمغادرة تُرسل للجديد وحده بحد ثلاث مرات، والتوصيات لا تظهر إلا إذا كفت البيانات."""
import json
import pathlib
import time
from urllib.parse import urlparse, parse_qs

from playwright.async_api import async_playwright

from common import URL, Checks, new_context, out, run

C = Checks('behavior')
ok = C.ok
SUM = json.loads((pathlib.Path(__file__).parent / 'fixtures' / 'hq_presence.json').read_text(encoding='utf-8'))
KEY = 'abcdefghijklmnopqrstuvwx'
SET = []


def rich(body):
    a = body['a']
    a['e30'].update({'install': 40, 'role_researcher': 30, 'role_supervisor': 4, 'start': 9, 'demo': 12})
    a['wk1'] = {'0': 12, '1': 3, '2-3': 2, '4+': 1}
    a['dw'] = {'t': [120, 0, 0], 'j': [300, 0, 0], 'p': [40, 0, 0], 'f': [90, 0, 0], 'u': [0, 80, 0], 'm': [0, 20, 0]}
    a['pd'] = [60, 10, 0]
    a['hs'] = {'1': 6, '4': 10, '5': 40}
    a['pm'] = {'a': 30, 'b': 20, 'c': 12, 'd': 8}
    a['ns'] = {'1': 40, '2': 20, '3+': 10}
    a['exN'] = {'o1': 14, 'o2+': 6, 't': 3}
    a['ex'] = {'o1': 14, 'o2+': 6, 't': 8, 'j': 2}
    a['launch'] = {'d': time.strftime('%Y-%m-%d', time.localtime(time.time() - 20 * 86400)), 'set': False}
    return body


async def hq(route):
    q = {k: v[0] for k, v in parse_qs(urlparse(route.request.url).query).items()}
    a = q.get('action')
    if route.request.method == 'POST':
        body = {'ok': True}
    elif a == 'ver':
        body = {'ok': True, 'v': '6.31'}
    elif q.get('key') != KEY:
        body = {'ok': True}
    elif a == 'launch':
        SET.append(q.get('d')); body = {'ok': True, 'launch': {'d': q.get('d'), 'set': True}}
    else:
        body = rich(json.loads(json.dumps(SUM)))
        if SET and SET[-1] != 'auto': body['a']['launch'] = {'d': SET[-1], 'set': True}
    await route.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'}, body=json.dumps(body, ensure_ascii=False))


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        errs = []
        # ——— غرفة القيادة ———
        ctx = await new_context(b, locale='ar', viewport={'width': 1366, 'height': 800})
        await ctx.route(lambda u: u.startswith('https://script.google.com/'), hq)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL, wait_until='domcontentloaded'); await pg.wait_for_timeout(600)
        await pg.click('[data-act="obRole"][data-role="researcher"]'); await pg.wait_for_timeout(200)
        await pg.fill('#qsTitle', 'بحث'); await pg.click('[data-act="obStart"]'); await pg.wait_for_timeout(800)
        await pg.evaluate(f"closeAllSheets(); localStorage.setItem(HQK, '{KEY}'); A.hqOpen({{}})"); await pg.wait_for_timeout(1400)
        t = await pg.locator('#hqBody .rm-trial').inner_text()
        ok('Now shows the trial day count', 'اليوم ٢١' in t and 'الإطلاق التجريبي' in t, t)
        await pg.evaluate("roomGo('behav')"); await pg.wait_for_timeout(300)
        body = await pg.locator('#hqBody').inner_text()
        ok('behaviour screen: funnel with the biggest drop named', 'أين تنقطع البداية' in body and 'أكبر انقطاع بين «اختاروا دورًا» و«بدأوا عملًا حقيقيًا»' in body, body[:400])
        ok('where new visitors leave, with the open-sheet case', 'شاشة اختيار الدور' in body and 'إعداد مشروع الباحث، ونافذة مفتوحة' in body)
        ok('where they stay: minutes per section, time of day, day length, sessions', all(x in body for x in ['أين يمكثون', 'الجذاذات', 'من ٩ ليلًا إلى ٣', 'أقل من ٥ دقائق', 'ثلاث فأكثر']))
        recs = await pg.evaluate("behRecs(HQS).map(r=>r.title)")
        ok('inferences drawn from behaviour', any('الجذاذات' in r for r in recs) and any('شاشة اختيار الدور' in r for r in recs) and any('ليل' in r or '٩ ليلًا' in r for r in recs) and any('أسبوعها الأول' in r for r in recs), recs)
        ok('the analyst on Now carries at most two of them', await pg.evaluate("hqAnalyst(HQS).recs.filter(r=>behRecs(HQS).some(b=>b.title===r.title)).length") <= 2)
        await pg.screenshot(path=out('room-behav.png'), full_page=True)
        rep = await pg.evaluate("roomReport(HQS)")
        ok('report opens with the trial day', 'اليوم ٢١ من الإطلاق التجريبي' in rep, rep[:120])
        # تعديل التاريخ
        await pg.evaluate("roomGo('now')"); await pg.wait_for_timeout(200)
        await pg.click('[data-act="rmLaunch"]'); await pg.wait_for_timeout(300)
        await pg.fill('#rmLd', '2026-12-25'); await pg.click('[data-act="rmLaunchSave"]'); await pg.wait_for_timeout(1200)
        ok('owner sets the launch day', SET == ['2026-12-25'] and 'منذ' in await pg.locator('#hqBody .rm-trial').inner_text(), SET)
        # بيانات قليلة: لا استنتاج
        n = await pg.evaluate("(()=>{const s=JSON.parse(JSON.stringify(HQS)); s.a.dw={}; s.a.pd=[3,0,0]; s.a.hs={}; s.a.exN={o1:2}; s.a.ex={o1:2}; s.a.e30={install:3}; s.a.wk1={}; return behRecs(s).length})()")
        ok('too little data: no inferences', n == 0, n)
        await ctx.close()

        # ——— الجهاز: التواجد والمغادرة ———
        ctx = await new_context(b, locale='ar', is_mobile=True, has_touch=True)
        sent = []

        async def cap(route):
            try: sent.append(json.loads(route.request.post_data or '{}'))
            except Exception: pass
            await route.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'}, body='{"ok":true}')
        await ctx.route(lambda u: u.startswith('https://script.google.com/'), cap)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL, wait_until='domcontentloaded'); await pg.wait_for_timeout(900)
        await pg.evaluate("PRS.last=Date.now(); prsTick(); prsTick()")
        o = await pg.evaluate("prsGet()")
        ok('presence counted on the device, on the onboarding screen', abs(o['m'].get('o1', 0) - .5) < 1e-9 and sum(o['h']) == .5, o)
        await pg.evaluate("PRS.last=Date.now()-120000; prsTick()")
        ok('no interaction in the last minute: not counted', abs((await pg.evaluate("prsGet()"))['m'].get('o1', 0) - .5) < 1e-9)
        await pg.evaluate("(()=>{const o=prsGet(); o.d=addDays(today(),-1); o.m={t:12.2,j:25,p:.2}; o.h=[0,0,0,0,3,1]; o.n=2; prsPut(o);})()")
        sent.clear()
        await pg.evaluate("prsRoll()"); await pg.wait_for_timeout(500)
        pres = [x for x in sent if x.get('ev') == 'pres']
        ok('yesterday sent once as a short code, no date or id', len(pres) == 1 and pres[0]['x'] == 'j25t12h4n2' and set(pres[0].keys()) <= {'t', 'ev', 'x', 'tz', 'role', 'dev', 'v', 'app'}, pres)
        await pg.evaluate("prsRoll()"); await pg.wait_for_timeout(300)
        ok('not sent twice', len([x for x in sent if x.get('ev') == 'pres']) == 1)
        sent.clear()
        for i in range(5):
            await pg.evaluate("(()=>{const x=JSON.parse(localStorage.getItem(EXIT_K)||'{}'); if(x.t) {x.t-=6*60e3; localStorage.setItem(EXIT_K, JSON.stringify(x));} exitMark();})()")
        await pg.wait_for_timeout(500)
        ex = [x['x'] for x in sent if x.get('ev') == 'exit']
        ok('new visitor exits: screen code, at most three a day', ex == ['o1.n'] * 3, ex)
        # المنظِّم ومن أوقف الإحصاء لا يُعدّان
        sent.clear()
        await pg.evaluate(f"localStorage.setItem(HQK,'{KEY}'); localStorage.removeItem(EXIT_K); PRS.last=Date.now(); prsTick(); exitMark(); localStorage.removeItem(HQK); state.settings.stats=false; localStorage.removeItem(EXIT_K); prsTick(); exitMark(); state.settings.stats=true")
        await pg.wait_for_timeout(400)
        ok('owner and stats-off devices are not counted', not [x for x in sent if x.get('ev') in ('exit', 'pres')], sent)
        # بعد الأسبوع الأول: لا مغادرات
        await pg.click('[data-act="obRole"][data-role="researcher"]'); await pg.wait_for_timeout(200)
        await pg.click('[data-act="obDemo"]'); await pg.wait_for_timeout(1300)
        await pg.evaluate("(()=>{const m=JSON.parse(localStorage.getItem(HQD)||'{}'); m.first=addDays(today(),-20); localStorage.setItem(HQD, JSON.stringify(m)); localStorage.removeItem(EXIT_K);})()")
        sent.clear(); await pg.evaluate("exitMark()"); await pg.wait_for_timeout(300)
        ok('after the first week no exit signal is sent', not [x for x in sent if x.get('ev') == 'exit'])
        await ctx.close()
        ok('no page errors', not errs, errs)
        await b.close()
    return C.finish()


if __name__ == '__main__':
    run(main)
