"""الدليل (guide.html) يعرض أسماء الأزرار بصيغة الدور المختار وجنسه، داخل بطاقات دوره وحدها."""
from playwright.async_api import async_playwright

from common import URL, Checks, new_context, run, watch_errors

PHRASES = ['اختاري ملف رسالتك', 'سجّلي صفحاتك', 'ادعي طالبًا']
# (الجنس، الدور) -> ما يُتوقع ظهوره من العبارات أعلاه
EXPECT = {
    ('f', 'researcher'): {'اختاري ملف رسالتك': True, 'سجّلي صفحاتك': True, 'ادعي طالبًا': False},
    ('m', 'researcher'): {'اختاري ملف رسالتك': False, 'سجّلي صفحاتك': False, 'ادعي طالبًا': False},
    ('f', 'supervisor'): {'اختاري ملف رسالتك': False, 'سجّلي صفحاتك': False, 'ادعي طالبًا': True},
}


async def main():
    C = Checks('guide')
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for (g, role), exp in EXPECT.items():
            ctx = await new_context(b, locale='ar')
            pg = await ctx.new_page()
            errs = []
            watch_errors(pg, errs)
            await pg.goto(URL + 'guide.html', wait_until='domcontentloaded')
            await pg.evaluate("(a)=>localStorage.setItem('masar_research_lab_v2',JSON.stringify({role:a[1],profile:{g:a[0]}}))", [g, role])
            await pg.reload(wait_until='domcontentloaded'); await pg.wait_for_timeout(900)
            t = await pg.evaluate("document.body.textContent")
            for ph in PHRASES:
                got = ph in t
                C.ok(f'{g}/{role}: «{ph}» {"shown" if exp[ph] else "not shown"}', got == exp[ph], got)
            C.ok(f'{g}/{role}: no page errors', not errs, errs[:3])
            await ctx.close()
        await b.close()
    return C.finish()


if __name__ == '__main__':
    run(main)
