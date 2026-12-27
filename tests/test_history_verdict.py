"""النسخ الداخلية (سجل الإصدارات على الجهاز)، وتعارض تعديلين من جهازين في المزامنة (Drive محاكى)، وحكم المشرف في المحضر حتى يصل إلى الطالب."""
from playwright.async_api import async_playwright

from common import URL, Checks, new_context, out, run

C = Checks('history_verdict')
ok = C.ok

async def fresh(b):
    ctx = await new_context(b, device_scale_factor=2, locale='ar')
    pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(URL, wait_until='domcontentloaded'); await pg.wait_for_timeout(600)
    return ctx, pg, errs

async def researcher(pg, title='بحث الاختبار'):
    await pg.click('[data-act="obRole"][data-role="researcher"]'); await pg.wait_for_timeout(200)
    await pg.fill('#qsTitle', title); await pg.click('[data-act="obStart"]'); await pg.wait_for_timeout(900)
    await pg.evaluate("closeAllSheets()")
    await pg.evaluate("""(()=>{const p=activeProject(); p.chapters.push({id:'chT',level:'تمهيد',title:'التمهيد',target:30,baseline:12,subAt:today(),fileAt:'',q:'',status:'قيد المراجعة',voice:null},{id:'ch1',level:'فصل',title:'الفصل الأول',target:40,baseline:0,subAt:'',fileAt:'',q:'',status:'قيد الكتابة',voice:null}); p.log.push({id:'l1',date:today(),written:3,read:0,chapterId:'ch1',at:1}); save(); render();})()""")

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        # ---------- 1. version history ----------
        ctx, pg, errs = await fresh(b); await researcher(pg)
        r = await pg.evaluate("""(async()=>{ await IDB.del('snapx'); await IDB.set('snaps',[{day:addDays(today(),-1),at:Date.now()-864e5,data:JSON.stringify(state)}]); const ix=await snapList(); return [ix.length, ix[0].why, !!(await IDB.get('snapd:'+ix[0].id)), await IDB.get('snaps')===undefined]; })()""")
        ok('old snapshot format migrates', r == [1, 'day', True, True], r)
        r = await pg.evaluate("""(async()=>{ await snapTake('day'); await snapTake('day'); await snapTake('restore'); const ix=await snapList(); return [ix.filter(x=>x.why==='day'&&x.day===today()).length, ix.filter(x=>x.why==='restore').length, ix.length]; })()""")
        ok('one snapshot per day, events kept apart', r[0] == 1 and r[1] == 1 and r[2] == 3, r)
        r = await pg.evaluate("""(async()=>{ for(let i=0;i<12;i++) await snapTake('del'); const ix=await snapList(); const keys=await IDB.keys(); return [ix.filter(x=>x.why!=='day').length, keys.filter(k=>String(k).startsWith('snapd:')).length, ix.length]; })()""")
        ok('event snapshots capped at 8, storage cleaned', r[0] == 8 and r[1] == r[2], r)
        # restore an internal copy: before it, the current state is saved
        await pg.evaluate("(async()=>{ await snapTake('day'); })()"); await pg.wait_for_timeout(200)
        await pg.evaluate("(()=>{ activeProject().title='عنوان بعد الخطأ'; save(); })()")
        await pg.evaluate("(async()=>{ await refreshStorage(); A.snapSheet(); })()"); await pg.wait_for_timeout(500)
        sheet = await pg.locator('.sheet').last.inner_text()
        ok('snapshot sheet lists reasons and times', 'نسخة اليوم' in sheet and 'قبل حذف مشروع' in sheet, sheet[:80].replace('\n', ' '))
        await pg.screenshot(path=out('h1-snaps.png'))
        idx = await pg.evaluate("STOR.snaps.findIndex(x=>x.why==='day'&&x.day===today())")
        await pg.evaluate(f"(async()=>{{ const x=STOR.snaps[{idx}]; await IDB.set('snapd:'+x.id, (await IDB.get('snapd:'+x.id)).replace('عنوان بعد الخطأ','بحث الاختبار')); }})()")
        await pg.evaluate(f"A.restoreSnap({{i:{idx}}})"); await pg.wait_for_timeout(700)
        await pg.locator('.sheet button', has_text='استبدل بياناتي').first.click(); await pg.wait_for_timeout(700)
        r = await pg.evaluate("(async()=>{ const ix=await snapList(); return [activeProject().title, ix[0].why]; })()")
        ok('restore works and keeps a copy of what was replaced', r == ['بحث الاختبار', 'restore'], r)
        await ctx.close()

        # ---------- 2. two devices edit the same record (Drive simulated) ----------
        ctx, pg, errs2 = await fresh(b); await researcher(pg)
        r = await pg.evaluate("""(async()=>{
          const p=activeProject(); state.settings.drive={sync:true, linked:true, syncId:'f1', at: Date.now()-60000}; save();
          syncStamp();                         // baseline stamps
          const m0=syncMeta(); Object.keys(m0.t).forEach(k=>m0.t[k]=Date.now()-120000); m0.dirty=false; syncMetaPut(m0);
          p.title='عنوان من الجوال'; save(); syncStamp();      // local edit after last sync
          const key='projects/'+p.id, mine=syncFlat(state)[key];
          const remoteShell=Object.assign({},mine,{title:'عنوان من الحاسوب'});
          const REMOTE={kind:'masar-sync',v:1,recs:{[key]:{t:Date.now()+5000,d:remoteShell}},devs:{}};
          window.driveAuth=async()=> (DRV.token='tok', DRV.exp=Date.now()+3600e3, 'tok');
          window.driveFind=async()=>({id:'f1'}); window.driveFolder=async()=>'fold';
          window.gapiFetch=async()=>({json:async()=>REMOTE});
          let up=null; window.driveWrite=async(n,c,id)=>{ if(n===SYNC_FILE) up=c; return id||'f1'; };
          await syncRun(false);
          const ix=await snapList(); const snap=await IDB.get('snapd:'+ix[0].id);
          return [activeProject().title, ix[0].why, snap.includes('عنوان من الجوال'), !!up];
        })()""")
        ok('newer edit wins, the other is kept in a conflict snapshot', r == ['عنوان من الحاسوب', 'conflict', True, True], r)
        toast = await pg.evaluate("[...document.querySelectorAll('.toast')].map(x=>x.innerText).join(' | ')")
        ok('the researcher is told plainly', 'عُدّل الشيء نفسه في جهازين' in toast, toast[:90])
        await ctx.close()

        # ---------- 3. supervisor verdict travels with the minutes ----------
        ctx, pg, errs3 = await fresh(b)
        await pg.click('[data-act="obRole"][data-role="supervisor"]'); await pg.fill('#qsName', 'د. أحمد'); await pg.click('[data-act="obSup"][data-k="add"]') if await pg.locator('[data-act="obSup"][data-k="add"]').count() else await pg.evaluate("A.obSup({k:'add'})")
        await pg.wait_for_timeout(500); await pg.evaluate("closeAllSheets()")
        note = await pg.evaluate("""(()=>{
          const s=normStudent({studentName:'نورة', key:'devX:p1', g:'f'}); s.lastReport={at:Date.now(), data:{t:'بحث', ch:[['تمهيد','التمهيد','قيد المراجعة',30,12,'',''],['فصل','الفصل الأول','قيد الكتابة',40,3,'','']]}};
          state.students.push(s); s.appr={}; s.appr[apKey(s.lastReport.data.ch[0])]={v:'ok',at:today()}; s.appr[apKey(s.lastReport.data.ch[1])]={v:'rev',at:today()}; save();
          const l=normLog({studentId:s.id, studentName:'نورة', date:today(), supervisorDecision:'أحسنتِ في التمهيد', nextAction:'تعديل الفصل الأول', nextDue:addDays(today(),10)}); state.supervisionLogs.push(l); save();
          return buildNote(l);
        })()""")
        ok('minutes carry both verdicts', note.get('ap') and [x[1] for x in note['ap']] == ['ok', 'rev'], note.get('ap'))
        txt = await pg.evaluate("(n)=>noteText(n)", note)
        ok('minutes text names them', 'حكم المشرف على المباحث: «التمهيد» معتمد؛ «الفصل الأول» يحتاج مراجعة' in txt)
        await pg.evaluate("A.newLog({sid: state.students[0].id})"); await pg.wait_for_timeout(400); form = await pg.locator('.sheet').last.inner_text()
        ok('supervisor sees what will be sent', 'يُرسل مع المحضر حكمك على المباحث' in form)
        await pg.screenshot(path=out('h2-sup-form.png'))
        await ctx.close()
        for check in [True, False]:
            ctx, pg, errs4 = await fresh(b); await researcher(pg)
            await pg.evaluate("(n)=>importNoteFlow(n)", note); await pg.wait_for_timeout(500)
            sh = await pg.locator('.sheet').last.inner_text()
            if check:
                ok('student sees the verdicts and is asked', 'حكم مشرفك' in sh and 'معتمد' in sh and 'يحتاج مراجعة' in sh)
                await pg.screenshot(path=out('h3-stu-import.png'))
            else:
                await pg.locator('#nVst').uncheck()
            await pg.locator('.sheet [data-ok]').click(); await pg.wait_for_timeout(600)
            r = await pg.evaluate("(()=>{const p=activeProject(); const t=p.chapters.find(c=>c.id==='chT'), f=p.chapters.find(c=>c.id==='ch1'); return [t.status, t.verdict&&t.verdict.v, f.status, f.verdict&&f.verdict.v, p.milestones.some(m=>m.title==='تعديل الفصل الأول')]})()")
            if check:
                ok('with consent: approved -> مكتمل, review -> قيد الكتابة, task added', r == ['مكتمل', 'ok', 'قيد الكتابة', 'rev', True], r)
                await pg.evaluate("A.tab({tab:'plan'})"); await pg.wait_for_timeout(400)
                body = await pg.locator('body').inner_text()
                ok('plan shows the verdict', 'اعتمده مشرفك' in body and 'طلب مشرفك مراجعته' in body)
                await pg.screenshot(path=out('h4-plan.png'))
            else:
                ok('without consent: verdict saved, status untouched', r[:4] == ['قيد المراجعة', 'ok', 'قيد الكتابة', 'rev'], r)
            errs3 += errs4
            await ctx.close()
        ok('no page errors', not (errs + errs2 + errs3), str((errs + errs2 + errs3)[:3]))
        await b.close()
    return C.finish()

run(main)
