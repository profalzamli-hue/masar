"""أدوات مشتركة لاختبارات مَسار (Playwright).

- عنوان التطبيق: http://localhost:$PORT/ (PORT افتراضيًا 8765)، ويخدمه tests/run_all.sh من docs/.
- مجلد المخرجات: متغير البيئة OUT (افتراضيًا tests/out).
- كل طلب لا يبدأ بـ http://localhost يُلغى، وطلبات script.google.com يُرد عليها بـ JSON وهمي.
- Checks تجمع الفحوص، وfinish() تعيد 1 إن فشل أي فحص.
"""
import os
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
PORT = int(os.environ.get('PORT', '8765'))
URL = f'http://localhost:{PORT}/'
OUT = pathlib.Path(os.environ.get('OUT') or (HERE / 'out')).resolve()
OUT.mkdir(parents=True, exist_ok=True)
# المنطقة الزمنية للمتصفح ثابتة ليتطابق «اليوم» والتاريخ الهجري بين الجهاز المحلي وCI
TIMEZONE = os.environ.get('TEST_TIMEZONE', 'Asia/Riyadh')

FAKE_GAS_BODY = '{"ok":true,"totals":{}}'


def out(name):
    """مسار ملف داخل مجلد المخرجات (نصًا، كما يريده Playwright)."""
    return str(OUT / name)


async def _external(route):
    url = route.request.url
    if url.startswith('https://script.google.com/'):
        await route.fulfill(status=200, content_type='application/json',
                            headers={'Access-Control-Allow-Origin': '*'}, body=FAKE_GAS_BODY)
    else:
        await route.abort()


async def guard(ctx):
    """يحجب كل الطلبات الخارجية في هذا السياق (المحلي وحده يمر)."""
    await ctx.route(lambda u: not u.startswith('http://localhost'), _external)


async def new_context(browser, **kw):
    kw.setdefault('viewport', {'width': 390, 'height': 844})
    kw.setdefault('timezone_id', TIMEZONE)
    ctx = await browser.new_context(**kw)
    await guard(ctx)
    return ctx


def watch_errors(page, errs, prefix=''):
    page.on('pageerror', lambda e: errs.append(prefix + str(e)))


class Checks:
    def __init__(self, name):
        self.name = name
        self.res = []

    def ok(self, label, cond, extra=''):
        cond = bool(cond)
        self.res.append((label, cond, str(extra)))
        print(('PASS ' if cond else 'FAIL ') + label, extra if extra != '' else '', flush=True)
        return cond

    @property
    def failed(self):
        return [r for r in self.res if not r[1]]

    def finish(self):
        n, bad = len(self.res), self.failed
        print(f'\nSUMMARY {self.name}: {n - len(bad)} / {n}', flush=True)
        for label, _, extra in bad:
            print('  FAILED:', label, extra)
        if not n:
            print('  no checks ran')
            return 1
        return 1 if bad else 0


def run(coro_fn):
    """يشغّل main() غير المتزامنة ويخرج برمزها."""
    import asyncio
    sys.exit(asyncio.run(coro_fn()))
