"""يولّد ملفي Word التجريبيين لاختبار ربط Word.

v1.docx: ثماني صفحات (16 فقرة)، وv2.docx: اثنتا عشرة صفحة (24 فقرة).
في كليهما عنوان Heading 1 «التمهيد» ثم عنوان فرعي Heading 2، ثم فقرات من 120 كلمة،
ويُحقن عدد الصفحات <Pages>N</Pages> في docProps/app.xml كما يحفظه Word.
المجلد: الوسيط الأول، أو متغير البيئة OUT، أو tests/out.
"""
import os
import pathlib
import re
import sys
import zipfile

import docx

WORDS_PER_PARA = 120
SPECS = {'v1.docx': (8, 16), 'v2.docx': (12, 24)}  # الاسم: (الصفحات، الفقرات)


def inject_pages(path, pages):
    tmp = path.with_suffix('.tmp')
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == 'docProps/app.xml':
                xml = data.decode('utf-8')
                if '<Pages>' in xml:
                    xml = re.sub(r'<Pages>\d*</Pages>', f'<Pages>{pages}</Pages>', xml)
                else:
                    xml = xml.replace('</Properties>', f'<Pages>{pages}</Pages></Properties>')
                data = xml.encode('utf-8')
            zout.writestr(item, data)
    os.replace(tmp, path)


def make(path, pages, paras):
    d = docx.Document()
    d.add_heading('التمهيد', level=1)
    d.add_heading('المطلب الأول: مفهوم المسألة', level=2)
    for _ in range(paras):
        d.add_paragraph(' '.join(['كلمة'] * WORDS_PER_PARA))
    d.save(path)
    inject_pages(path, pages)


def ensure(outdir=None, force=False):
    outdir = pathlib.Path(outdir or os.environ.get('OUT') or pathlib.Path(__file__).resolve().parent / 'out')
    outdir.mkdir(parents=True, exist_ok=True)
    made = []
    for name, (pages, paras) in SPECS.items():
        p = outdir / name
        if force or not p.exists():
            make(p, pages, paras)
        with zipfile.ZipFile(p) as z:
            assert f'<Pages>{pages}</Pages>' in z.read('docProps/app.xml').decode('utf-8'), name
        made.append(p)
    return made


if __name__ == '__main__':
    for p in ensure(sys.argv[1] if len(sys.argv) > 1 else None, force=True):
        print('wrote', p)
