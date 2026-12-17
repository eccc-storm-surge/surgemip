#!/usr/bin/env bash

# plot-only entry point: assumes the filtered surge loadprogs outputs are already
# available (i.e. run_all_filter_surge.sh has been run at least once); does NOT
# re-run dat_filter

set -e -u
export PYTHONPATH=$(pwd)/src:${PYTHONPATH}

export EXP_ID=SURGEMIP_FLT_LOWFREQ_SURGE

inp_dir=data/loadprogs/SURGEMIP_FLT_LOWFREQ_SURGE

if ! ls ${inp_dir}/merged_*.dat > /dev/null 2>&1; then
    echo "No merged loadprogs outputs found in ${inp_dir}." >&2
    echo "Run 'pixi run surge_flt_lowfreq' (or ./run_all_filter_surge.sh) first." >&2
    exit 1
fi

log_file="surge_validation_${EXP_ID}.log"
echo "${EXP_ID} plotting logs in ${log_file}"
python -u src/surge_validation/experiments/surgemip/surge_flt_lowfreq.py >& ${log_file}