#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
LOG=chain_log_y.txt
: > "$LOG"
python -B prepare_live_media.py media_x media_y >> "$LOG" 2>&1
( cd ../.. && python -B native_prototype/xemu_test/runner_observed_frt8.py --profile "native_prototype/zone_walk_link/media_y/profile.json" --scenario "native_prototype/zone_walk_link/media_y/scenario.json" --output "native_prototype/xemu_test/runs/zwl1_y_zone_walk_live_12" --deadline 1500 >> "native_prototype/zone_walk_link/$LOG" 2>&1 )
python -B verify_run.py --live --run ../xemu_test/runs/zwl1_y_zone_walk_live_12 >> "$LOG" 2>&1
echo CHAIN_OK >> "$LOG"
