#!/usr/bin/env bash
# يشغّل كل اختبارات مَسار: يخدم docs/ محليًا، يولّد ملفات Word، يشغّل الاختبارات بالترتيب، ويخرج بالفشل إن فشل أيّها.
#   bash tests/run_all.sh                 # الكل
#   bash tests/run_all.sh test_guide      # اختبارات بعينها (بلا .py)
# متغيرات: PORT (8765)، OUT (tests/out)، PYTHON (python3)، TEST_TIMEOUT بالثواني لكل اختبار (900)
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(dirname "$HERE")"
PY="${PYTHON:-python3}"
export PORT="${PORT:-8765}"
export OUT="${OUT:-$HERE/out}"
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"; export OUT
export PYTHONUNBUFFERED=1
export TEST_TIMEOUT="${TEST_TIMEOUT:-900}"

TESTS=(test_qa_lab test_word_link test_hours_disclosure_restore test_history_verdict test_feminine_layer test_guide test_khizana_drafts test_guard_dashboard test_backup_safety test_laptop_focus test_hq_guests test_command_room test_road test_feedback test_behavior test_recorder test_readwise_ideas)
[ "$#" -gt 0 ] && TESTS=("$@")

url_ok() { "$PY" - "$1" <<'EOF'
import sys, urllib.request
try:
    urllib.request.urlopen(sys.argv[1], timeout=2).read(1); sys.exit(0)
except Exception:
    sys.exit(1)
EOF
}

BASE="http://localhost:$PORT/"
if url_ok "$BASE"; then
  echo "المنفذ $PORT مشغول بخادم آخر. أوقفه أو شغّل: PORT=8799 bash tests/run_all.sh" >&2
  exit 2
fi

echo "== serving $ROOT/docs on $BASE"
( cd "$ROOT/docs" && exec "$PY" -m http.server "$PORT" ) >"$OUT/server.log" 2>&1 &
SRV=$!
# shellcheck disable=SC2329  # يُستدعى من trap
cleanup() { kill "$SRV" 2>/dev/null; wait "$SRV" 2>/dev/null; }
trap cleanup EXIT INT TERM

ready=0
for _ in $(seq 1 100); do
  if url_ok "${BASE}index.html"; then ready=1; break; fi
  kill -0 "$SRV" 2>/dev/null || break
  sleep 0.2
done
if [ "$ready" != 1 ]; then echo "الخادم لم يجهز:" >&2; cat "$OUT/server.log" >&2; exit 2; fi

declare -a NAMES=() CODES=() SECS=()
step() { # name, command...
  local name="$1"; shift
  local t0=$SECONDS code
  echo; echo "== $name"
  if command -v timeout >/dev/null 2>&1; then
    timeout "$TEST_TIMEOUT" "$@" 2>&1 | tee "$OUT/$name.log"; code=${PIPESTATUS[0]}
  else
    "$@" 2>&1 | tee "$OUT/$name.log"; code=${PIPESTATUS[0]}
  fi
  [ "$code" = 124 ] && echo "TIMEOUT after ${TEST_TIMEOUT}s" | tee -a "$OUT/$name.log"
  NAMES+=("$name"); CODES+=("$code"); SECS+=("$((SECONDS - t0))")
}

step check_secrets "$PY" "$HERE/check_secrets.py"
step make_docx "$PY" "$HERE/make_docx.py" "$OUT"
for t in "${TESTS[@]}"; do
  t="${t%.py}"
  if [ ! -f "$HERE/$t.py" ]; then echo "لا يوجد اختبار: $t" >&2; NAMES+=("$t"); CODES+=(127); SECS+=(0); continue; fi
  step "$t" "$PY" "$HERE/$t.py"
done

fail=0
{
  echo "masar tests — $(date -u +%FT%TZ) — APP_VERSION $(grep -oE "const APP_VERSION = '[^']+'" "$ROOT/docs/index.html" | grep -oE "[0-9][0-9.]*")"
  for i in "${!NAMES[@]}"; do
    if [ "${CODES[$i]}" = 0 ]; then s=PASS; else s="FAIL(${CODES[$i]})"; fail=1; fi
    printf '%-32s %-9s %4ss\n' "${NAMES[$i]}" "$s" "${SECS[$i]}"
  done
} | tee "$OUT/summary.txt"
# fail لا يخرج من الأنبوب أعلاه، فيُعاد حسابه
grep -q 'FAIL(' "$OUT/summary.txt" && fail=1
[ "$fail" = 0 ] && echo "ALL PASSED" || echo "SOME TESTS FAILED (see $OUT)"
exit "$fail"
