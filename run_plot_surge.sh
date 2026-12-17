#!/usr/bin/env bash

# plot-only entry point: assumes the merged loadprogs outputs are already available
# (i.e. run_all_surge.sh has been run at least once); does NOT run loadprogs

set -e -u
export PYTHONPATH=$(pwd)/src:${PYTHONPATH}

export EXP_ID=SURGEMIP_SURGE

cfg_file=config/${EXP_ID}.cfg

if [ ! -f  ${cfg_file} ]; then
    echo "Global config file does not exist: ${cfg_file}"
    exit 1
else
    . ${cfg_file}
fi

# verify that all merged loadprogs outputs are present
missing=0
for label in "${!label_to_merged_loadprogs_outfile[@]}"; do
    merged_file=${label_to_merged_loadprogs_outfile[${label}]}
    if [ ! -s "${merged_file}" ]; then
        echo "Missing or empty merged loadprogs output: ${merged_file}" >&2
        missing=1
    fi
done

if (( missing )); then
    echo "Run 'pixi run surge' (or the corresponding run_all script) first to create the merged loadprogs outputs." >&2
    exit 1
fi

log_file="surge_validation_surge_${EXP_ID}.log"
echo "SURGE plotting logs in ${log_file}"
python -u src/surge_validation/experiments/surgemip/surge.py >& ${log_file}