"""غرفة القيادة: كل شاشاتها تعمل، والبحث والأوامر بـ Ctrl+K، والمدد، والبث الحي، والتقرير، والإغلاق، والجوال."""
import json
import pathlib
import time
from urllib.parse import urlparse, parse_qs

from playwright.async_api import async_playwright

from common import URL, Checks, new_context, out, run

C = Checks('command_room')
ok = C.ok
SUM = json.loads((pathlib.Path(__file__).parent / 'fixtures' / 'hq_summary.json').read_text(encoding='utf-8'))
KEY = 'abcdefghijklmnopqrstuvwx'
now = lambda: int(time.time() * 1000)
LIVE = []


async def hq(route):
    q = {k: v[0] for k, v in parse_qs(urlparse(route.request.url).query).items()}
    a = q.get('action')
    if a == 'ver':
        body = {'ok': True, 'v': '6.28'}
    elif q.get('key') != KEY:
        body = {'ok': True}
    elif a == 'live':
        LIVE.append(1)
        body = {'ok': True, 'live': [[now() - 60000, 'install', '', 'Asia/Riyadh', 'phone', '6.28.0', ''], [now() - 120000, 'tool', 'mihak', 'Asia/Dubai', 'desktop', '6.28.0', 'researcher']]}
    else:
        body = json.loads(json.dumps(SUM))
        d = lambda k: time.strftime('%Y-%m-%d', time.localtime(time.time() - k * 86400))
        body['a']['bd90'] = {d(k): 10 for k in range(90)}
        body['a']['in90'] = {d(k): 1 for k in range(90)}
        body['feedback'] = [{'id': 'f1', 'at': '2026-12-30T10:00:00Z', 'type': 'idea', 'text': 'أقترح تصدير الخطة إلى إكسل', 'contact': '', 'status': 'new'}] + body.get('feedback', [])[:3]
    await route.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'}, body=json.dumps(body, ensure_ascii=False))


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        errs = []
        ctx = await new_context(b, locale='ar', viewport={'width': 1366, 'height': 800})
        await ctx.grant_permissions(['clipboard-read', 'clipboard-write'])
        await ctx.route(lambda u: u.startswith('https://script.google.com/'), hq)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL, wait_until='domcontentloaded'); await pg.wait_for_timeout(600)
        await pg.click('[data-act="obRole"][data-role="researcher"]'); await pg.wait_for_timeout(200)
        await pg.fill('#qsTitle', 'بحث'); await pg.click('[data-act="obStart"]'); await pg.wait_for_timeout(800)
        await pg.evaluate(f"closeAllSheets(); localStorage.setItem(HQK, '{KEY}'); A.settings({{}})"); await pg.wait_for_timeout(500)
        ok('settings box has one entry: the command room', await pg.locator('#hqWrap button').count() == 1 and 'غرفة القيادة' in await pg.locator('#hqWrap').inner_text())
        await pg.click('#hqWrap [data-act="hqOpen"]'); await pg.wait_for_timeout(1200)
        ids = await pg.evaluate("roomList().map(x => x.id)")
        ok('owner sees 6 groups and 17 screens', len(ids) == 17 and await pg.locator('.rm-gh').count() == 6, ids)
        empty = []
        for i in ids:
            await pg.evaluate(f"roomGo('{i}')"); await pg.wait_for_timeout(120)
            txt = (await pg.locator('#hqBody').inner_text()).strip()
            if len(txt) < 20: empty.append(i)
        ok('every screen renders content', not empty, empty)
        await pg.screenshot(path=out('room-settings.png'))
        # range
        await pg.evaluate("roomGo('growth')"); await pg.wait_for_timeout(200)
        await pg.select_option('[data-change="roomRange"]', '7'); await pg.wait_for_timeout(300)
        t7 = await pg.locator('#hqBody .hq-t').first.inner_text()
        await pg.select_option('[data-change="roomRange"]', '90'); await pg.wait_for_timeout(300)
        t90 = await pg.locator('#hqBody .hq-t').first.inner_text()
        ok('range switches the figures (7 vs 90 days)', '٧' in t7 and '٩٠' in t90 and t7 != t90, [t7, t90])
        ok('range selector hidden where unused', await pg.evaluate("roomGo('inbox'), document.querySelector('#rmRange').hidden"))
        # Ctrl+K
        await pg.keyboard.press('Control+KeyK'); await pg.wait_for_timeout(250)
        ok('Ctrl+K opens the command palette', await pg.locator('#rmCmd').count() == 1)
        await pg.keyboard.type('إكسل'); await pg.wait_for_timeout(200)
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(400)
        ok('palette finds a message by its text and opens it in the inbox', await pg.evaluate("roomCur().id") == 'inbox' and await pg.locator('#m-f1').count() == 1)
        await pg.keyboard.press('Control+KeyK'); await pg.wait_for_timeout(150); await pg.keyboard.type('الحارس'); await pg.wait_for_timeout(150); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(300)
        ok('palette jumps to a screen', await pg.evaluate("roomCur().id") == 'guard')
        # live
        await pg.evaluate("roomGo('live')"); await pg.wait_for_timeout(900)
        lt = await pg.locator('#hqBody').inner_text()
        ok('live feed shows events in words, without ids', 'ثبّت مَسار' in lt and 'استعمل: لوحة مِحَكّ' in lt and 'الإمارات' in lt, lt[:300])
        # report
        await pg.evaluate("roomGo('report')"); await pg.wait_for_timeout(200)
        await pg.click('[data-act="roomRepCopy"]'); await pg.wait_for_timeout(300)
        clip = await pg.evaluate("navigator.clipboard.readText()")
        ok('report copies a text summary', clip.startswith('تقرير مَسار') and 'تثبيتات جديدة' in clip and '\n\n\n' not in clip, clip[:200])
        # Esc
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(300)
        ok('Esc returns to Masar', await pg.locator('#room').count() == 0 and not await pg.evaluate("document.body.classList.contains('room-on')"))
        ok('global Ctrl+K toolkit still works outside the room', await pg.evaluate("(document.dispatchEvent(new KeyboardEvent('keydown',{key:'k',code:'KeyK',ctrlKey:true,bubbles:true})), sheetStack.length)") == 1)
        await ctx.close()
        # phone
        ctx = await new_context(b, locale='ar', is_mobile=True, has_touch=True)
        await ctx.route(lambda u: u.startswith('https://script.google.com/'), hq)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL, wait_until='domcontentloaded'); await pg.wait_for_timeout(600)
        await pg.click('[data-act="obRole"][data-role="researcher"]'); await pg.wait_for_timeout(200)
        await pg.fill('#qsTitle', 'بحث'); await pg.click('[data-act="obStart"]'); await pg.wait_for_timeout(800)
        await pg.evaluate(f"closeAllSheets(); localStorage.setItem(HQK, '{KEY}'); A.hqOpen({{}})"); await pg.wait_for_timeout(1200)
        side = await pg.evaluate("document.querySelector('.rm-side').getBoundingClientRect().left >= innerWidth - 2")
        ok('phone: sections drawer hidden until the menu is tapped', side)
        await pg.click('.rm-menu'); await pg.wait_for_timeout(400)
        ok('phone: menu opens the sections drawer', await pg.evaluate("document.querySelector('#room').classList.contains('nav-open')"))
        await pg.click('#rmNav [data-s="inbox"]'); await pg.wait_for_timeout(400)
        ok('phone: choosing a section closes the drawer', await pg.evaluate("[roomCur().id, document.querySelector('#room').classList.contains('nav-open')]") == ['inbox', False])
        ok('phone: no horizontal scroll', await pg.evaluate("document.querySelector('.rm-view').scrollWidth <= document.querySelector('.rm-view').clientWidth + 1"))
        await pg.screenshot(path=out('room-phone.png'))
        ok('no page errors', not errs, errs[:3])
        await ctx.close(); await b.close()
    return C.finish()

run(main)
