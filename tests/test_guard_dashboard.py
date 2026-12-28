"""حارس مَسار في لوحة المنظِّم: يُقرأ ملخص حقيقي أخرجه كود الخادم نفسه (tests/fixtures/hq_summary.json)،
فتظهر المحاولات المريبة مرتبة ومعها أزرارها، وتُرسل أوامر الإيقاف والنسخ وتغيير المفتاح، ومع الخادم القديم تظهر رسالة التحديث."""
import json
import time
import pathlib
from urllib.parse import urlparse, parse_qs

from playwright.async_api import async_playwright

from common import URL, Checks, new_context, out, run

C = Checks('guard_dashboard')
ok = C.ok
SUM = json.loads((pathlib.Path(__file__).parent / 'fixtures' / 'hq_summary.json').read_text(encoding='utf-8'))
KEY = 'abcdefghijklmnopqrstuvwx'
NEWKEY = 'n' * 40
CALLS = []
MODE = {'old': False, 'today': ''}
APPV = ['']


def summary():
    s = json.loads(json.dumps(SUM))
    if MODE['old']:
        s.pop('guard', None)
        return s
    g = s['guard']
    day = MODE['today'].replace('-', '')
    g['days'] = {day: list(g['days'].values())[0]}
    s['a']['tool'] = {'guard': [5, 1, 0], 'kz-alam': [2, 0, 0], 'mihak': [9, 0, 0]}
    s['a']['toolP'] = {'guard': 4, 'mihak': 12}
    s['a']['e30'].update({'install': 20, 'role_researcher': 14, 'role_supervisor': 2, 'start': 10})
    s['a']['wk1'] = {'0': 3, '1': 2, '2-3': 4, '4+': 1}
    s['a']['err'] = {'idb': {APPV[0]: 4}, 'js': {APPV[0]: 3, '6.20.0': 1}}
    s['a']['vFirst'] = {APPV[0]: MODE['today'], '6.22.0': '2026-12-01'}
    s['a']['vDay'] = {MODE['today']: {APPV[0]: 9, '6.22.0': 1}}
    s['a']['resp'] = {'first': 5, 'done': 30, 'nFirst': 3, 'oldest': int(time.time() * 1000) - 2 * 86400000}
    s['a']['arch'] = {'rows': 0, 'upto': '', 'at': 0, 'url': ''}
    s['guard']['health']['khz']['hist'] = {'2026-12-20': [100, 20], '2026-12-21': [2500, 300]}
    g['seen'] = [{'id': MODE.get('me', 'xxxx'), 'n': 'iPhone · Safari', 'f': int(time.time() * 1000) - 86400000 * 3, 'l': int(time.time() * 1000) - 60000, 'c': 4}, {'id': 'zzzz', 'n': 'Windows · Chrome', 'f': int(time.time() * 1000) - 86400000 * 9, 'l': int(time.time() * 1000) - 86400000 * 2, 'c': 2}]
    return s


async def hq(route):
    q = {k: v[0] for k, v in parse_qs(urlparse(route.request.url).query).items()}
    CALLS.append(q)
    a = q.get('action')
    if q.get('key') not in (KEY, NEWKEY):
        body = {'ok': True}
    elif a == 'lock':
        body = {'ok': True, 'lock': 0 if q.get('h') == '0' else 4102444800000}
    elif a == 'backup':
        body = {'ok': True, 'backup': {'at': 1, 'day': '2026-12-28', 'rows': {'events': 10}, 'url': 'https://docs.google.com/spreadsheets/d/b'}}
    elif a == 'export':
        body = summary() if MODE['old'] else {'ok': True, 'export': {'kind': 'masar-hq-export', 'v': 1, 'at': 'x', 'events': [['h'], [1], [2]], 'feedback': [['h'], [1]]}}
    elif a == 'rotate':
        body = summary() if MODE['old'] else {'ok': True, 'key': NEWKEY}
    else:
        body = summary()
    await route.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'}, body=json.dumps(body, ensure_ascii=False))


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await new_context(b, device_scale_factor=2, locale='ar')
        await ctx.route(lambda u: u.startswith('https://script.google.com/'), hq)
        pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL, wait_until='domcontentloaded'); await pg.wait_for_timeout(600)
        MODE['today'] = await pg.evaluate("today()")
        await pg.click('[data-act="obRole"][data-role="researcher"]'); await pg.wait_for_timeout(200)
        await pg.fill('#qsTitle', 'بحث'); await pg.click('[data-act="obStart"]'); await pg.wait_for_timeout(800)
        await pg.evaluate(f"closeAllSheets(); localStorage.setItem(HQK, '{KEY}'); A.hqOpen && A.hqOpen();"); await pg.wait_for_timeout(1200)
        MODE['me'] = (await pg.evaluate("hqDv()"))[:4]
        APPV[0] = await pg.evaluate("APP_VERSION")
        await pg.evaluate("hqLoad()"); await pg.wait_for_timeout(800)
        tb = (await pg.locator('#hqBody').inner_text()).replace('\n', ' ')
        ok('dashboard opens on «الآن» with tabs and a guard banner', 'الأمان' in tb and 'الحارس:' in tb and 'المحلل' in tb, tb[:200])
        last0 = [c for c in CALLS if c.get('key') and not c.get('action')][-1]
        ok('organizer device id and name sent', len(last0.get('dv', '')) == 12 and last0.get('dn'), last0)
        await pg.screenshot(path=out('g0-now.png'))
        await pg.locator('.hq-tabs [data-act=hqTab][data-v=use]').click(); await pg.wait_for_timeout(300)
        tb = (await pg.locator('#hqBody').inner_text()).replace('\n', ' ')
        ok('usage tab ranks tools by name with change', 'أكثر الأدوات استعمالًا' in tb and tb.index('لوحة مِحَكّ') < tb.index('حارس العزو') and '▼' in tb and 'جديدة' in tb, tb[:300])
        ok('Khizana 30-day chart with near-cap note', 'خدمة الخزانة يومًا بيوم' in tb and 'اقتربت من الحد' in tb, tb[-300:])
        await pg.screenshot(path=out('g2-tools.png'))
        await pg.locator('.hq-tabs [data-act=hqTab][data-v=aud]').click(); await pg.wait_for_timeout(300)
        tb = (await pg.locator('#hqBody').inner_text()).replace('\n', ' ')
        ok('funnel and week-1 return', 'من التثبيت إلى العودة' in tb and 'اختاروا دورًا' in tb and 'عاد ٧٠٪' in tb, tb[:400])
        ok('version adoption line', 'الانتقال إلى الإصدار الأحدث' in tb and 'بعد ٠' not in tb and ('بلغ ٨٠٪' in tb), tb[-500:])
        await pg.screenshot(path=out('g3-aud.png'), full_page=True)
        await pg.locator('.hq-tabs [data-act=hqTab][data-v=inbox]').click(); await pg.wait_for_timeout(300)
        tb = (await pg.locator('#hqBody').inner_text()).replace('\n', ' ')
        ok('inbox shows response times and oldest new message', 'أول ردّ منك' in tb and 'ساعات' in tb and 'يومين' in tb and 'أقدم رسالة جديدة' in tb, tb[:300])
        await pg.locator('.hq-tabs [data-act=hqTab][data-v=sec]').click(); await pg.wait_for_timeout(300)
        tb = (await pg.locator('#hqBody').inner_text()).replace('\n', ' ')
        ok('errors card with codes and versions; guard warns for current version', 'الأعطال' in tb and 'التخزين الداخلي' in tb and 'إشارة عطل في الإصدار' in tb, tb[:600])
        ok('security tab lists organizer devices, marks this one', 'من يرى اللوحة' in tb and 'هذا الجهاز' in tb and 'Windows' in tb and 'Chrome' in tb, tb[-400:])
        t = (await pg.locator('.hq-gd').first.inner_text()).replace('\n', ' ')
        ok('guard card at the top of the dashboard', 'حارس مَسار' in t, t[:120])
        ok('headline counts decisions needed', 'يحتاج قرارك' in t or 'تحتاج قرارك' in t or 'يحتاجان قرارك' in t, t[:160])
        ok('wrong-key attempts flagged with rotate button', 'بمفتاح خاطئ في آخر ساعة' in t and await pg.locator('.hq-gd [data-act=hqRotate]').count() >= 1, t[:300])
        ok('flood flagged, figures said to be safe', 'فوق الحد' in t and 'أرقام اللوحة سليمة' in t, t[:400])
        ok('duplicate/rapid messages reported', 'مكررة أو متتابعة' in t, t)
        ok('privacy line present', 'لا يرى الخادم عناوين الأجهزة' in (await pg.locator('.hq-gd').first.inner_html()))
        await pg.locator('.hq-gd').first.scroll_into_view_if_needed()
        await pg.screenshot(path=out('g1-guard.png'))
        # lock
        await pg.locator('.hq-gd [data-act=hqGuardLock][data-h="6"]').first.click(); await pg.wait_for_timeout(300)
        await pg.locator('.sheet [data-ok]').click(); await pg.wait_for_timeout(600)
        ok('lock sends action with hours', any(c.get('action') == 'lock' and c.get('h') == '6' for c in CALLS))
        # backup
        await pg.locator('.hq-gd [data-act=hqBackup]').last.click(); await pg.wait_for_timeout(600)
        ok('backup action sent', any(c.get('action') == 'backup' for c in CALLS))
        # export to this device
        async with pg.expect_download() as dl:
            await pg.locator('.hq-gd [data-act=hqExport]').last.click()
        d = await dl.value
        ok('export downloads a dated JSON file', d.suggested_filename.startswith('masar-hq-') and d.suggested_filename.endswith('.json'), d.suggested_filename)
        await pg.wait_for_timeout(300)
        ok('export toast shows counts and fingerprint', 'بصمتها' in (await pg.locator('#toast').inner_text()))
        # rotate
        await pg.locator('.hq-gd [data-act=hqRotate]').last.click(); await pg.wait_for_timeout(300)
        await pg.locator('.sheet [data-ok]').click(); await pg.wait_for_timeout(800)
        k = await pg.evaluate("localStorage.getItem(HQK)")
        ok('rotate stores the new key on this device', k == NEWKEY, k)
        last = [c for c in CALLS if c.get('key') and not c.get('action')][-1]
        ok('dashboard reloads with the new key', last.get('key') == NEWKEY, last)
        # old server
        MODE['old'] = True
        await pg.evaluate("hqLoad()"); await pg.wait_for_timeout(800)
        t = (await pg.locator('.hq-gd').first.inner_text()).replace('\n', ' ')
        ok('old server: card explains the update', 'بعد تحديث الخادم' in t, t[:120])
        await pg.evaluate("setTimeout(() => A.hqRotate(), 0)"); await pg.wait_for_timeout(400)
        await pg.locator('.sheet [data-ok]').click(); await pg.wait_for_timeout(600)
        ok('old server: rotate does not touch the key', (await pg.evaluate("localStorage.getItem(HQK)")) == NEWKEY)
        ok('no page errors', not errs, errs[:3])
        await ctx.close(); await b.close()
    return C.finish()

run(main)
