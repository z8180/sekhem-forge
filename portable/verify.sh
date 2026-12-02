#!/usr/bin/env bash
# Runs the whole test suite after a restore. Exit code 0 only if everything passes.
set -uo pipefail
cd "$(dirname "$0")/.."
fail=0
run() { echo "== $1"; shift; "$@" || { echo "FAILED: $*"; fail=1; }; }
run "sentinel tests" python3 -m unittest discover -s sentinel -p 'test_*.py'
run "tools tests" python3 -m unittest discover -s tools -p 'test_*.py'
run "assessor tests" python3 -m unittest discover -s assessor -p 'test_*.py'
run "portable tests" python3 -m unittest discover -s portable -p 'test_*.py'
run "queue validation" python3 tools/queuecheck.py
run "sword (simulated attacks must all be caught)" python3 sentinel/sword.py
run "defensive audit" python3 sentinel/audit.py
run "data guard (no client data in this repo)" python3 sentinel/dataguard.py
if [ "$fail" = 0 ]; then echo "VERIFY: ALL PASSED"; else echo "VERIFY: FAILURES ABOVE"; fi
exit $fail
