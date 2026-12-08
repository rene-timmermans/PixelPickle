#!/bin/sh
# Runs all tests in tests/ (without a screen) and prints an overview. Does not stop at the first failure.
# Usage: tools/run_tests.sh [python]      (default: .venv/bin/python if present, otherwise python3)
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${1:-}"
[ -n "$PY" ] || { [ -x "$ROOT/.venv/bin/python" ] && PY="$ROOT/.venv/bin/python" || PY=python3; }
# without a screen by default; CI on Windows uses the real windows platform (offscreen has no system fonts there)
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-offscreen}"
LOG=$(mktemp -d)
failed=""
n=0
for t in "$ROOT"/tests/test_*.py "$ROOT"/tests/smoke.py; do
    name=$(basename "$t")
    n=$((n + 1))
    start=$(date +%s)
    # Windows keeps the settings in the registry instead of XDG_CONFIG_HOME: start every test with none
    [ "${OS:-}" = "Windows_NT" ] && MSYS2_ARG_CONV_EXCL='*' reg delete 'HKCU\Software\PixelPickle' /f > /dev/null 2>&1
    if timeout 900 "$PY" -I "$t" > "$LOG/$name.log" 2>&1; then
        echo "ok    $name ($(( $(date +%s) - start ))s)"
    else
        echo "FAIL  $name ($(( $(date +%s) - start ))s)"
        failed="$failed $name"
        tail -25 "$LOG/$name.log" | sed 's/^/      /'
    fi
done
if [ -n "$failed" ]; then
    echo "Failed:$failed (of $n)"
    exit 1
fi
echo "All $n tests passed"
