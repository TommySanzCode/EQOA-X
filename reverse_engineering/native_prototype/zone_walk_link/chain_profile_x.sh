#!/usr/bin/env bash
# Profiling diagnostic of the instrumented D package (validation cached, rdtsc counters on the HUD). Fails fast.
set -euo pipefail
cd "$(dirname "$0")"
LOG=chain_log_x.txt
: > "$LOG"
python -B build.py 2>&1 | grep -v "^nxdk-c" >> "$LOG" || true
test -f build_report.json && python -c "import json,sys;r=json.load(open('build_report.json'));sys.exit(0 if r['status']=='linked_inspected' and r['build_id']=='ZWL1-20260914-D' else 1)"
python -B prepare_media.py media_x >> "$LOG" 2>&1
( cd ../.. && python -B native_prototype/xemu_test/runner_observed_frt8.py --profile "native_prototype/zone_walk_link/media_x/profile.json" --scenario "native_prototype/zone_walk_link/media_x/scenario.json" --output "native_prototype/xemu_test/runs/zwl1_x_zone_walk_profile_12" --deadline 1500 >> "native_prototype/zone_walk_link/$LOG" 2>&1 )
python -B verify_run.py --run ../xemu_test/runs/zwl1_x_zone_walk_profile_12 >> "$LOG" 2>&1
echo CHAIN_OK >> "$LOG"
