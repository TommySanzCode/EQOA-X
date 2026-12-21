#!/usr/bin/env bash
# ZWL1-B: package the eighteen-cell block, rebuild, run and verify the autopilot and live-pad xemu scenarios. Fails fast.
set -euo pipefail
cd "$(dirname "$0")"
LOG=chain_log_b.txt
: > "$LOG"
python -B prepare_zone.py world_zone_cells_examples_d >> "$LOG" 2>&1
python -B prepare_inputs.py world_zone_cells_examples_d >> "$LOG" 2>&1
python -B test_host.py >> "$LOG" 2>&1
python -B build.py 2>&1 | grep -v "^nxdk-c" >> "$LOG" || true
test -f build_report.json && python -c "import json,sys;r=json.load(open('build_report.json'));sys.exit(0 if r['status']=='linked_inspected' and r['build_id']=='ZWL1-20260914-D' else 1)"
python -B prepare_media.py media_s >> "$LOG" 2>&1
( cd ../.. && python -B native_prototype/xemu_test/runner_observed_frt8.py --profile "native_prototype/zone_walk_link/media_s/profile.json" --scenario "native_prototype/zone_walk_link/media_s/scenario.json" --output "native_prototype/xemu_test/runs/zwl1_s_zone_walk_10" --deadline 1500 >> "native_prototype/zone_walk_link/$LOG" 2>&1 )
python -B verify_run.py --run ../xemu_test/runs/zwl1_s_zone_walk_10 >> "$LOG" 2>&1
python -B prepare_live_media.py media_s media_t >> "$LOG" 2>&1
( cd ../.. && python -B native_prototype/xemu_test/runner_observed_frt8.py --profile "native_prototype/zone_walk_link/media_t/profile.json" --scenario "native_prototype/zone_walk_link/media_t/scenario.json" --output "native_prototype/xemu_test/runs/zwl1_t_zone_walk_live_10" --deadline 1500 >> "native_prototype/zone_walk_link/$LOG" 2>&1 )
python -B verify_run.py --live --run ../xemu_test/runs/zwl1_t_zone_walk_live_10 >> "$LOG" 2>&1
python -B record_outcome.py target_outcome_g.json zwl1_s_zone_walk_10 zwl1_t_zone_walk_live_10 >> "$LOG" 2>&1
echo CHAIN_OK >> "$LOG"
