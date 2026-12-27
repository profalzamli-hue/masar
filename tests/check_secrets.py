"""يفحص أن ملفات الاختبارات وسير العمل لا تحوي مفاتيح حقيقية.

الاستعمال: python3 tests/check_secrets.py [مسار ...]   (افتراضيًا: tests/ و.github/)
يخرج بـ 1 إن وُجد ما يشبه مفتاحًا حقيقيًا. المفتاح الوهمي في test_qa_lab.py مسموح.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIP_DIRS = {'out', '__pycache__', '.git', 'node_modules'}
SKIP_EXT = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.docx', '.zip', '.woff2', '.ttf', '.pdf', '.pyc'}
ALLOWED = {'testkey1234567890ab'}  # المفتاح الوهمي لمختبر الجودة

PATTERNS = [
    ('Google API key', r'AIza[0-9A-Za-z_\-]{30,}'),
    ('Anthropic key', r'sk-ant-[0-9A-Za-z_\-]{16,}'),
    ('OpenAI-style key', r'\bsk-(?:proj-|live-|test-)?[0-9A-Za-z_\-]{20,}'),
    ('GitHub token', r'\b(?:ghp|gho|ghu|ghs|ghr)_[0-9A-Za-z]{30,}'),
    ('GitHub fine-grained token', r'github_pat_[0-9A-Za-z_]{40,}'),
    ('AWS access key', r'\b(?:AKIA|ASIA)[0-9A-Z]{16}\b'),
    ('Slack token', r'\bxox[abposr]-[0-9A-Za-z\-]{10,}'),
    ('Google OAuth token', r'\bya29\.[0-9A-Za-z_\-]{20,}'),
    ('Google OAuth client secret', r'GOCSPX-[0-9A-Za-z_\-]{20,}'),
    ('Stripe key', r'\b(?:sk|rk)_live_[0-9A-Za-z]{16,}'),
    ('Private key block', r'-----BEGIN [A-Z ]*PRIVATE KEY-----'),
    ('Bearer literal', r'Bearer\s+[0-9A-Za-z_\-\.]{30,}'),
    ('Generic secret assignment', r'(?i)\b(?:api[_-]?key|secret|token|password)\b\s*[:=]\s*["\'][0-9A-Za-z_\-\.]{24,}["\']'),
]
RX = [(n, re.compile(p)) for n, p in PATTERNS]


def files(paths):
    for p in paths:
        p = pathlib.Path(p)
        if p.is_file():
            yield p
            continue
        for f in sorted(p.rglob('*')):
            if f.is_file() and not (set(f.relative_to(p).parts[:-1]) & SKIP_DIRS) and f.suffix.lower() not in SKIP_EXT:
                yield f


def main(argv):
    targets = argv or [ROOT / 'tests', ROOT / '.github']
    targets = [t for t in map(pathlib.Path, targets) if t.exists()]
    me = pathlib.Path(__file__).resolve()
    hits, n = [], 0
    for f in files(targets):
        if f.resolve() == me:
            continue  # أنماط هذا الملف نفسه
        n += 1
        try:
            text = f.read_text(encoding='utf-8')
        except UnicodeDecodeError:
            continue
        for ln, line in enumerate(text.splitlines(), 1):
            for name, rx in RX:
                for m in rx.finditer(line):
                    if m.group(0) in ALLOWED or any(a in m.group(0) for a in ALLOWED):
                        continue
                    hits.append(f'{f.relative_to(ROOT) if ROOT in f.resolve().parents else f}:{ln}: {name}: {m.group(0)[:12]}…')
    print(f'secret scan: {n} files in', ', '.join(str(t) for t in targets))
    for h in hits:
        print('  SECRET?', h)
    print('secret scan:', 'FAIL' if hits else 'PASS')
    return 1 if hits else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
