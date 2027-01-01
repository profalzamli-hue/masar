"""المطّلعون على لوحة المنظِّم: رابط باسم صاحبه لمرة واحدة، ولوحة للقراءة فقط عند المطّلع،
وقائمة المطّلعين (عدد الدخول والمدة) للمالك وحده، ونقل المنح القديم إلى مفتاح خاص."""
import json
import pathlib
import time
from urllib.parse import urlparse, parse_qs, unquote

from playwright.async_api import async_playwright

from common import URL, Checks, new_context, out, run

C = Checks('hq_guests')
ok = C.ok
SUM = json.loads((pathlib.Path(__file__).parent / 'fixtures' / 'hq_summary.json').read_text(encoding='utf-8'))
OWNER = 'abcdefghijklmnopqrstuvwx'
TOK = 'T' * 32
GKEY = 'g' * 48
AHKEY = 'a' * 48
now = lambda: int(time.time() * 1000)
ST = {'guests': [{'id': 'gahdal', 'n': 'د. عبد الرحمن الأهدل', 'c': now() - 9 * 864e5, 'u': 0, 'f': 0, 'l': 0, 'v': 0, 'm': 0, 'dn': '', 'rv': 0, 'legacy': 1, 'adv': '', 'mig': 0, 'pend': ''}],
      'claimed': False, 'calls': [], 'beats': 0, 'old': False}


def summary(role):
    s = json.loads(json.dumps(SUM))
    s['role'] = role
    s['guard']['seen'] = [{'id': ST.get('me', 'xxxx'), 'n': 'iPhone · Safari', 'f': now() - 864e5 * 30, 'l': now(), 'c': 9}, {'id': 'ahda', 'n': 'Windows · Chrome', 'f': now() - 864e5 * 10, 'l': now() - 3600e3, 'c': 3}]
    if role == 'owner':
        s['guests'] = ST['guests']
    else:
        s['me'] = 'د. فلان'
        for k in ('guests', 'sheet'):
            s.pop(k, None)
        s['guard'].pop('seen', None)
    if ST['old']:
        s.pop('role', None); s.pop('guests', None)
    return s


async def hq(route):
    q = {k: v[0] for k, v in parse_qs(urlparse(route.request.url).query).items()}
    ST['calls'].append(q)
    a, k = q.get('action'), q.get('key')
    if a == 'claim':
        body = {'ok': False, 'err': 'used'} if ST['claimed'] else {'ok': True, 'key': GKEY, 'n': 'د. فلان'}
        ST['claimed'] = True
    elif k == OWNER:
        if a == 'grant':
            body = {'ok': True, 'token': TOK, 'id': 'gx', 'n': unquote(q.get('n', ''))}
            ST['guests'].append({'id': 'gx', 'n': q.get('n'), 'c': now(), 'u': 0, 'f': 0, 'l': 0, 'v': 0, 'm': 0, 'dn': '', 'rv': 0, 'legacy': 0, 'adv': '', 'mig': 0, 'pend': 'wait'})
        elif a == 'revoke':
            for g in ST['guests']:
                if g['id'] == q.get('id'):
                    g['rv'] = now()
            body = {'ok': True}
        elif a == 'adopt':
            ST['guests'][0]['adv'] = q.get('dv4'); ST['guests'][0]['dn'] = 'Windows · Chrome'
            body = {'ok': True}
        elif a:
            body = {'ok': True}
        elif q.get('dv', '').startswith('ahda'):
            body = {'ok': True, 'swap': AHKEY, 'n': 'د. عبد الرحمن الأهدل'}
            ST['guests'][0].update({'mig': now(), 'adv': ''})
        else:
            body = summary('owner')
    elif k in (GKEY, AHKEY):
        if a == 'beat':
            ST['beats'] += 1; body = {'ok': True}
        elif a:
            body = {'ok': False, 'err': 'owner'}
        else:
            body = summary('guest')
    else:
        body = {'ok': True}
    await route.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'}, body=json.dumps(body, ensure_ascii=False))


async def onboard(pg):
    await pg.goto(URL, wait_until='domcontentloaded'); await pg.wait_for_timeout(600)
    await pg.click('[data-act="obRole"][data-role="researcher"]'); await pg.wait_for_timeout(200)
    await pg.fill('#qsTitle', 'بحث'); await pg.click('[data-act="obStart"]'); await pg.wait_for_timeout(800)
    await pg.evaluate("closeAllSheets()")


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        errs = []
        # ===== المالك
        ctx = await new_context(b, locale='ar')
        await ctx.route(lambda u: u.startswith('https://script.google.com/'), hq)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await onboard(pg)
        await pg.evaluate(f"localStorage.setItem(HQK, '{OWNER}'); A.hqOpen({{}})"); await pg.wait_for_timeout(900)
        ST['me'] = (await pg.evaluate("hqDv()"))[:4]
        await pg.evaluate("roomGo('admin')"); await pg.wait_for_timeout(300)
        await pg.click('#hqBody [data-act="hqShare"]'); await pg.wait_for_timeout(300)
        await pg.click('[data-act="hqGrant"]'); await pg.wait_for_timeout(300)
        ok('grant asks for the name first', not any(c.get('action') == 'grant' for c in ST['calls']) and await pg.locator('#hqGn').count() == 1)
        await pg.fill('#hqGn', 'د. فلان'); await pg.click('[data-act="hqGrant"]'); await pg.wait_for_timeout(600)
        msg = await pg.input_value('#hqGmsg')
        wa = await pg.get_attribute('.sheet a[href^="https://wa.me/"]', 'href')
        ok('WhatsApp message is addressed by name, personal and single-use', msg.startswith('د. فلان') and 'خاص بك' in msg and 'مرة واحدة' in msg and '#hqg=' + TOK in msg and 'hqg%3D' + TOK in wa, msg)
        ok('the master key never appears in the message', OWNER not in msg and OWNER not in wa)
        await pg.evaluate("closeAllSheets(); roomGo('access')"); await pg.wait_for_timeout(900)
        tb = (await pg.locator('#hqBody').inner_text()).replace('\n', ' ')
        ok('owner sees the access list with Dr. Abdulrahman Al-Ahdal stored by name', 'المطّلعون على اللوحة' in tb and 'د. عبد الرحمن الأهدل' in tb and 'بالمفتاح العام القديم' in tb and 'د. فلان' in tb and 'لم يفتح رابطه بعد' in tb, tb[-900:])
        ok('owner can pick his device among seen devices', await pg.locator('[data-act="hqAdopt"][data-dv="ahda"]').count() == 1 and await pg.locator(f'[data-act="hqAdopt"][data-dv="{ST["me"]}"]').count() == 0)
        await pg.click('[data-act="hqAdopt"][data-dv="ahda"]'); await pg.wait_for_timeout(800)
        ok('adopt call sent for his device', any(c.get('action') == 'adopt' and c.get('dv4') == 'ahda' and c.get('id') == 'gahdal' for c in ST['calls']))
        await pg.screenshot(path=out('hg-owner.png'), full_page=True)
        await pg.evaluate("roomGo('audit')"); await pg.wait_for_timeout(300)
        ok('owner has the decisions log screen', 'سجل القرارات' in (await pg.locator('#room').inner_text()))
        await pg.evaluate("closeAllSheets(); roomClose()")
        await ctx.close()

        # ===== جهاز د. عبد الرحمن: ينتقل إلى مفتاحه الخاص
        ctx = await new_context(b, locale='ar')
        await ctx.route(lambda u: u.startswith('https://script.google.com/'), hq)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await onboard(pg)
        await pg.evaluate(f"localStorage.setItem('masar_hq_dv', 'ahdadevice12'); localStorage.setItem(HQK, '{OWNER}'); hqLoad()"); await pg.wait_for_timeout(900)
        ok('his device swaps the master key for his personal key', await pg.evaluate("[localStorage.getItem(HQK), hqGuest()]") == [AHKEY, True])
        await ctx.close()

        # ===== المطّلع الجديد: الرابط لمرة واحدة
        ctx = await new_context(b, locale='ar')
        await ctx.route(lambda u: u.startswith('https://script.google.com/'), hq)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await onboard(pg)
        await pg.goto(URL + '#hqg=' + TOK); await pg.wait_for_timeout(1500)
        ok('link activates the personal key on this device', await pg.evaluate("[localStorage.getItem(HQK), localStorage.getItem('masar_hq_role'), location.hash]") == [GKEY, 'guest', ''])
        ok('welcome names him', 'باسم د. فلان' in (await pg.locator('#toast').inner_text()))
        await pg.evaluate("A.settings({})"); await pg.wait_for_timeout(900)
        box = await pg.locator('#hqWrap').inner_text()
        ok('guest box: read-only, no grant/lists/lab buttons', 'للقراءة فقط' in box and await pg.locator('#hqWrap [data-act="hqShare"]').count() == 0 and await pg.locator('#hqWrap [data-act="mrjAdmin"]').count() == 0, box)
        await pg.evaluate("closeAllSheets(); A.hqOpen({})"); await pg.wait_for_timeout(900)
        nav = (await pg.locator('#rmNav').inner_text()).replace('\n', ' ')
        ok('guest room hides keys, decisions log and organizer tools', 'المطّلعون والمفاتيح' not in nav and 'سجل القرارات' not in nav and 'أدوات المنظِّم' not in nav and 'الحارس' in nav, nav)
        tb = ''
        nb = 0
        for sc in ('guard', 'health', 'versions', 'now', 'settings'):
            await pg.evaluate(f"roomGo('{sc}')"); await pg.wait_for_timeout(250); tb += (await pg.locator('#hqBody').inner_text()).replace('\n', ' ')
            nb += await pg.locator('#room [data-act="hqRotate"], #room [data-act="hqExport"], #room [data-act="hqBackup"], #room [data-act="hqGuardLock"], #room [data-act="hqShare"], #room [data-act="hqRevoke"]').count()
        await pg.evaluate("roomGo('access')"); await pg.wait_for_timeout(250)
        ok('guest forced away from access screen', await pg.evaluate("roomCur().id") != 'access')
        n_owner_btns = nb
        ok('guest never sees the access list or owner controls', 'المطّلعون على اللوحة' not in tb and 'من يرى اللوحة' not in tb and n_owner_btns == 0, [n_owner_btns, tb[-300:]])
        await pg.evaluate("roomGo('inbox')"); await pg.wait_for_timeout(300)
        ok('guest cannot change message status', await pg.locator('#hqBody [data-act="hqStatus"]').count() == 0)
        ok('no Drive sheet link for guest', await pg.locator('#room a:has-text("جدول اللوحة")').count() == 0)
        await pg.screenshot(path=out('hg-guest.png'), full_page=True)
        await ctx.close()

        # الرابط نفسه على جهاز آخر: مرفوض
        ctx = await new_context(b, locale='ar')
        await ctx.route(lambda u: u.startswith('https://script.google.com/'), hq)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await onboard(pg)
        await pg.goto(URL + '#hqg=' + TOK); await pg.wait_for_timeout(1500)
        ok('second device refused: link is single-use', await pg.evaluate("localStorage.getItem(HQK)") is None and 'لمرة واحدة' in (await pg.locator('#toast').inner_text()))
        await ctx.close()

        # الخادم القديم: رسالة تحديث واضحة
        ST['old'] = True
        ctx = await new_context(b, locale='ar')
        await ctx.route(lambda u: u.startswith('https://script.google.com/'), hq)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await onboard(pg)
        await pg.evaluate(f"localStorage.setItem(HQK, '{OWNER}'); A.hqOpen({{}})"); await pg.wait_for_timeout(900)
        await pg.evaluate("roomGo('access')"); await pg.wait_for_timeout(300)
        ok('old server: access card asks for the server update', 'تحديث الخادم إلى ٦٫٢٧' in (await pg.locator('#hqBody').inner_text()))
        await ctx.close()
        ok('no page errors', not errs, errs[:3])
        await b.close()
    return C.finish()

run(main)
