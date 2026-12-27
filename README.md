# مَسار: رفيق رحلتك البحثية

أداة متابعة وانضباط للباحث والمشرف في الدراسات العليا: ورد يومي محسوب حتى موعد التسليم، وجذاذات تفصل النقل عن التلخيص عن التعليق، ومحاضر لقاءات تبيّن ما على الطالب وما على المشرف، ومتابعة اعتماد الخطة، ومشرف مساعد يقيس جودة كتابة المبحث.

- التطبيق: https://profalzamli-hue.github.io/masar/
- دليل الاستخدام: https://profalzamli-hue.github.io/masar/guide.html
- عدّة التجربة لفصل دراسي: https://profalzamli-hue.github.io/masar/pilot.html
- الحقوق: جميع الحقوق محفوظة لأحمد بن علي الزاملي. استعمال التطبيق مجاني، ونسخه أو تعديله أو إعادة نشره بإذن مكتوب. التفصيل في [LICENSE](LICENSE).

## المبادئ الحاكمة

1. **لا خادم.** لا حسابات ولا قاعدة بيانات مركزية. البيانات في متصفح المستخدم، ونسخها في مكان يملكه هو: مجلد على جهازه، أو Google Drive الخاص به.
2. **البساطة والتركيز.** كل إضافة يجب أن تخدم المتابعة والانضباط. فما سواهما يكون تكاملًا مع أداة أخرى لا بناءً داخل التطبيق. مَسار ليس محرر نصوص ولا مكتبة شاملة.
3. **العربية أولًا.** واجهة من اليمين، وأرقام عربية، وتاريخ هجري بتقويم أم القرى، ومطابقة العدد والمعدود.
4. **يعمل دون إنترنت.** تطبيق ويب تقدّمي (PWA) يُثبّت على الشاشة الرئيسية.

## البنية

```
docs/                 ← ما ينشره GitHub Pages
  index.html          ← التطبيق كله: HTML وCSS وJavaScript في ملف واحد
  guide.html          ← دليل الاستخدام (إنفوجرافيك)
  pilot.html          ← عدّة التجربة والاستبانات
  sw.js               ← عامل الخدمة: يخزّن الملفات للعمل دون إنترنت
  manifest.webmanifest, icons, mark.svg
  fonts/              ← IBM Plex Sans Arabic وAmiri (OFL)
  vendor/             ← qrcode-generator (MIT) وjsQR (Apache-2.0)، يُحمَّلان عند الحاجة فقط
```

لا أداة بناء ولا اعتماديات. افتح `docs/index.html` عبر خادم محلي وعدّل مباشرة:

```bash
cd docs && python3 -m http.server 8765
```

### أقسام index.html

| القسم | ما فيه |
|---|---|
| الثوابت | `STAGES` و`PLAN_STEPS` و`CATS` و`OWNERS` وأشكال العدد `W` |
| الحالة والترحيل | `freshState()` و`normProject()` و`normStudent()` و`migrate()`؛ المفتاح `masar_research_lab_v2` في localStorage |
| الحساب | `calc(p)` للورد اليومي، و`dueState()` و`stageState()` و`pstepState()` للألوان |
| الواجهات | `viewToday` (الفقاعة) و`viewPlan` و`viewJuth` و`viewAI` و`viewSupNotes` للباحث؛ و`viewStudents` و`viewStudent` و`viewMeetings` و`viewDept` للمشرف |
| الروابط | `buildReport` و`buildNote` و`shortLink()` و`decodeAnyLink()` و`routeLink()` |
| Word | كاتب ZIP وdocx يدوي بحواشٍ حقيقية، وقارئ docx في `readDocx()` |
| حماية البيانات | `IDB` و`snapshotDaily()` و`writeFolderBackup()` و`trustCard()` |
| Google Drive | `GOOGLE` و`driveSync()` و`driveShareReport()` و`drivePull()` |
| المشرف المساعد | `CRIT` و`quickChecks()` و`aiPrompt()` و`aiCall()` و`parseAiReply()` |
| الأفعال | الكائن `A` (نقرات `data-act`) و`C` (تغيّر `data-change`) و`I` (إدخال `data-input`) |

### صيغ الروابط

كل ما يتنقل بين الأجهزة يمر في جزء الرابط بعد `#`، فلا يصل إلى أي خادم:

| الصيغة | المحتوى |
|---|---|
| `#r=` و`#rz=` | تقرير الباحث لمشرفه (`z` تعني مضغوطًا بـ deflate-raw ثم base64url) |
| `#m=` و`#mz=` | محضر لقاء من المشرف إلى الطالب |
| `#t=` و`#tz=` | قالب جامعة أو قسم |
| `#k=` و`#kz=` | مؤشرات مشرف مجمّعة بلا أسماء |

التقرير ملخص فقط: الإنجاز والمراحل والمطلوبات والمعوقات ومعدّل تقييم المشرف المساعد. لا جذاذات ولا مصادر ولا نصوص.

### تفعيل Google Drive

الميزة مخفية حتى تُملأ القيم في `const GOOGLE = { clientId, apiKey, appId }`:

1. في Google Cloud Console أنشئ مشروعًا، وفعّل Google Drive API وGoogle Picker API.
2. اضبط شاشة الموافقة (OAuth consent screen) واطلب النطاق `drive.file` وحده، وهو نطاق غير حساس لا يرى إلا الملفات التي أنشأها التطبيق أو اختارها المستخدم.
3. أنشئ OAuth Client ID من نوع Web application، وأضف `https://profalzamli-hue.github.io` في Authorized JavaScript origins.
4. أنشئ API key وقيّده بـ Picker API وبالموقع نفسه. و`appId` هو رقم المشروع (Project number).

### المشرف المساعد

- الفحص السريع (`quickChecks`) يجري على الجهاز دون شبكة.
- التقييم إما بنسخ الطلب إلى مساعد المستخدم بحسابه، وإما بمفتاحه الخاص (Gemini أو Claude) المحفوظ في `localStorage['masar_ai_private']` خارج حالة التطبيق، فلا يدخل النسخ الاحتياطية.
- يُطلب من النموذج أن يختم بكتلة JSON فيها `scores.c1…c7` و`priorities` و`summary`.

### الاختبار والنشر

- الاختبارات اليدوية والآلية تُجرى بـ Playwright على `http.server` محلي.
- عند كل إصدار: ارفع `APP_VERSION` في index.html، وغيّر `CACHE` في sw.js ليصل التحديث إلى الأجهزة.
- يُنشر تلقائيًا من فرع `main` مجلد `/docs` عبر GitHub Pages.

## المساهمة

مرحّب بالاقتراحات والملاحظات. ولا تُقبل مساهمة في الشيفرة إلا باتفاق مكتوب يسبقها على حقوقها. وقبل اقتراح ميزة اسأل: هل تخدم المتابعة والانضباط؟ وهل تبقي البيانات عند صاحبها؟

---

## English summary

Masar is a privacy-first, offline-capable PWA that helps graduate researchers and their supervisors in Arabic and Islamic studies keep a daily writing pace, structured research notes, dated supervision minutes with obligations on both sides, research-proposal approval tracking, and an AI "assistant supervisor" that scores chapter drafts. There is no server: data lives in the user's browser, backups go to a folder or Google Drive the user owns, and everything exchanged between devices travels in URL fragments. Single-file app in `docs/index.html`, no build step. All rights reserved; free to use, see LICENSE.

## ميثاق البساطة

قيمة مَسار أنه أداة متابعة وانضباط، لا محرر نصوص ولا مكتبة شاملة. وكل تطوير يلتزم بما يلي:

1. **سؤال واحد لكل شاشة.** «اليوم»: ماذا أفعل الآن؟ «الخطة»: أين أنا من بحثي؟ «الجذاذات»: أين مادتي؟ «المساعد»: هل مبحثي جيد؟ «المشرف»: ما المطلوب بيننا؟ وما لا يجيب عن سؤال الشاشة ينتقل إلى غيرها.
2. **مستويان لا ثالث لهما (الإفصاح التدريجي، نيلسن).** ما يُحتاج كل يوم ظاهر، وما سواه تحت قسم مطوي أو شاشة ثانية. لا طيّ داخل طيّ.
3. **قسم واحد ظاهر.** الصفحات الطويلة تُقسم بشريط أقسام (`secTabs`)، ويُعرض منها قسم واحد كل مرة.
4. **يحسب التطبيق ولا يسأل (قانون تِسلر).** الورد والألوان والمواعيد المقترحة تُحسب تلقائيًا، والإعدادات للاستثناء.
5. **ميزانية ثابتة.** خمسة أقسام للباحث وقسمان للمشرف. الصفحة الرئيسية لا تزيد على شاشة ونصف على الجوال. زر أساسي واحد في كل شاشة، والأفعال النادرة (الترتيب والحذف) داخل نافذة التعديل.
6. **بوابة الإضافة («قل لا أولًا»، Basecamp).** لا تدخل ميزة إلا إذا خدمت المتابعة والانضباط، واحتاجها أكثر المستخدمين، ولم يُغنِ عنها التكامل مع أداة أخرى. ومثاله: بيانات الطبعات وصيغ التوثيق تُؤخذ من [مسند](https://masnad.org) بدل بناء مكتبة. وكل إضافة تقابلها إزالة أو إخفاء.
7. **قِس قبل أن تحكم.** عدد العناصر القابلة للضغط وطول كل شاشة يُقاسان بعد كل إصدار؛ وهما في الإصدار ٤٫٢: «اليوم» ٢١ عنصرًا في شاشة ونصف، و«الخطة» ٩ عناصر.
