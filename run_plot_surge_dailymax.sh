#!/usr/bin/env bash

# plot-only entry point: assumes the daily-max loadprogs outputs are already
# available (i.e. run_all_surge_dailymax.sh has been run at least once);
# does NOT recompute the daily max matches

set -e -u
export PYTHONPATH=$(pwd)/src:${PYTHONPATH}

export EXP_ID=SURGEMIP_SURGE_DAILYMAX

inp_dir=data/loadprogs/SURGEMIP_SURGE_DAILYMAX

if ! ls ${inp_dir}/merged_*.dat > /dev/null 2>&1; then
    echo "No merged loadprogs outputs found in ${inp_dir}." >&2
    echo "Run 'pixi run surge_daily_max' (or ./run_all_surge_dailymax.sh) first." >&2
    exit 1
fi

log_file="surge_validation_surge_${EXP_ID}.log"
echo "SURGE (daily max) plotting logs in ${log_file}"
python -u src/surge_validation/experiments/surgemip/surge_daily_max.py >& ${log_file}