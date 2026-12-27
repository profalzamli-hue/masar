"""طبقة صيغة الباحثة/المشرفة (FEMD): تعمل للدورين، وتبقي عناوين المستخدم كما كتبها، ولا أخطاء صفحة."""
from playwright.async_api import async_playwright

from common import URL, Checks, new_context, out, run, watch_errors

TITLE = 'رسالتي في العقيدة'


async def main():
    C = Checks('feminine_layer')
    ok = C.ok
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for role in ['researcher', 'supervisor']:
            ctx = await new_context(b, device_scale_factor=2, locale='ar')
            pg = await ctx.new_page()
            errs = []
            watch_errors(pg, errs)
            await pg.goto(URL, wait_until='domcontentloaded'); await pg.wait_for_timeout(500)
            await pg.click(f'[data-act="obRole"][data-role="{role}"]'); await pg.wait_for_timeout(300)
            await pg.click('#qsG [data-v="f"]')
            if role == 'researcher':
                await pg.fill('#qsTitle', TITLE); await pg.click('[data-act="obStart"]')
            else:
                await pg.fill('#qsName', 'د. هند'); await pg.click('[data-act="obDemo"]')
            await pg.wait_for_timeout(1200)
            on = await pg.evaluate('FEMD.on')
            size = await pg.evaluate('FEMD.t.size+FEMD.rx.length')
            print(role, 'layer:', on, 'dict size:', size)
            ok(f'{role}: feminine layer on', on is True, on)
            ok(f'{role}: dictionary loaded', isinstance(size, (int, float)) and size > 100, size)
            await pg.screenshot(path=out(f'g-{role}-1.png'))
            if role == 'researcher':
                for i, act in enumerate(["A.tkOpen()", "closeAllSheets(); A.tab({tab:'plan'})", "A.settings()", "closeAllSheets(); A.reportSheet()"]):
                    await pg.evaluate(act); await pg.wait_for_timeout(600)
                    await pg.screenshot(path=out(f'g-{role}-{i + 2}.png'))
                ok('researcher: title stored as typed', await pg.evaluate("activeProject().title") == TITLE)
                ok('researcher: title shown unchanged', TITLE in await pg.evaluate("document.body.innerText"))
            else:
                await pg.evaluate("A.tab({tab:'students'})"); await pg.wait_for_timeout(600)
                await pg.screenshot(path=out(f'g-{role}-2.png'))
            ok(f'{role}: no page errors', not errs, errs[:3])
            await ctx.close()
        await b.close()
    return C.finish()


if __name__ == '__main__':
    run(main)
