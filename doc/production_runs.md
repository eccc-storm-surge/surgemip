# SurgeMIP production runs

Plotting runs, submitted through `ord_soumet` from the project root:

```sh
pixi run <task>
```

> They read the merged loadprogs output an earlier full run produced, so they
> are only correct while the data has not changed. See
> [When the data changes](#when-the-data-changes).

## Production runs

| Task | Run script | Module | Output |
| --- | --- | --- | --- |
| `twl-plot` | `run_plot_twl.sh` | `twl.py` | `TWL_GLOBAL` |
| `twl-no-google-plot` | `run_plot_twl_no_google.sh` | `twl_no_google.py` | `TWL_GLOBAL_NO_GOOGLE` |
| `surge-plot` | `run_plot_surge.sh` | `surge.py` | `SURGE_GLOBAL` |
| `surge_flt_lowfreq-plot` | `run_plot_surge_flt_lowfreq.sh` | `surge_flt_lowfreq.py` | `FLT_LOWFREQ_SURGE` |
| `surge_daily_max-plot` | `run_plot_surge_dailymax.sh` | `surge_daily_max.py` | `SURGE_DAILY_MAX_GLOBAL` |
| `tides-plot` | `run_plot_tides.sh` | `tide.py` | `TIDES_GLOBAL` |
| `tides-no-google-plot` | `run_plot_tides_no_google.sh` | `tide_no_google.py` | `TIDES_GLOBAL_NO_GOOGLE` |

Modules are under `src/surge_validation/experiments/surgemip/`, in the
`surge_validation` submodule: commit plotting and scoring changes there first.
Output prefixes are relative to `SURGEMIP_`; the full directory is

```
data/plots/surgemip/<prefix>_<start>_<end>_<version>
```

for example `SURGEMIP_TWL_GLOBAL_2013010100_2018123100_V9`.

The tide tasks pass `-mach ppp7`; the rest go to `ppp8`.

**Two different things are called `EXP_ID`.** The one in the run script and
config selects the *inputs*, `data/loadprogs/<EXP_ID>/`. The one naming the
*outputs* is hardcoded in each module, along with the version suffix: `V9` for
twl, twl_no_google, surge and surge_daily_max; `V3` for surge_flt_lowfreq;
`V2` for the two tide experiments. Bumping it means editing the module, not the
run script.

## Not production

`twl-2013-plot`, for the single-year 2013 comparison; its directory ends in
`_2013`. It still regenerates per-station plots, where production sets
`overwrite_station_plots` to `False`.

## What a run produces

Into `data/plots/surgemip/<label>/`:

| Path | |
| --- | --- |
| `map_scores_<score ids>.png` | one figure per pair of scores |
| `map_scores_vs_ref_<score ids>.png` | the same, relative to the reference |
| `map_best_model_<score id>.png` | pie, winner map and per-station panel |
| `*.stations.csv` | station index to station ID |
| `annual_extremes_maps/` | the same, for annual min and max |
| `timeseries_b2b_/`, `spectra/`, `tide-analysis/` | per-station plots |
| `txt_scores/scores.csv` | the scores, for the preview tool |

`SCORE_IDS` is split in two, so map figures come in pairs: gamma2 with sigma,
rmse with mePmO.

Scores are recomputed from the `.dat` files every run. `scores.csv` is written
and never read by the library, only by the preview tool. `calculate_scores`
`False` skips the score-versus-lead-time plotting stage, not the scoring.
Per-station plots are reused unless `overwrite_station_plots` is `True`; maps
are always redrawn.

## When the data changes

A plotting run re-reads the merged `.dat` files but does not rebuild them. If
the raw model output changed, run the full task first:

```sh
pixi run twl                 # ./run_all_twl.sh
pixi run surge               # ./run_all_surge.sh
pixi run tides               # ./run_all_tides.sh
pixi run surge_flt_lowfreq   # ./run_all_filter_surge.sh
pixi run cmd                 # ./run_all_surge_dailymax.sh
```

`run_plot_*.sh` checks that the merged files exist and are nonempty and exits
naming the full task if not, but cannot tell whether they are current.

Two caches then go stale, silently:

- **Per-station plots**, kept whatever their age because
  `overwrite_station_plots` is `False`. Set it back to `True` or delete
  `timeseries_b2b_`, `spectra` and `tide-analysis`.
- **The version suffix**, which makes a run against changed data overwrite the
  previous result in place. Bump it to keep both.

To redraw one map figure without a cluster job:

```sh
pixi run python src/surgemip/tools/preview_best_model_map.py \
    --kind vs_ref --score-id rmse mePmO \
    --out-dir data/plots/surgemip/SURGEMIP_TWL_GLOBAL_2013010100_2018123100_V9
```

It reads `scores.csv` and caches station coordinates beside it, so a styling
change can be judged in about fifteen seconds. Its default coordinates path is
a home directory and needs overriding elsewhere.

## Checking on and stopping a run

```sh
jobctl status -c ppp8 -u olh001
jobctl delete -c ppp8 <jobid>
```

There is no `qdel` or `qstat` on the login host, and `ord_soumet` only submits.
The run appends to `surge_validation_twl_<EXP_ID>.log`.

The log announces every station it walks through whether or not it draws
anything, so `b2b plots for ...` lines are **not** evidence of progress. Count
files instead:

```sh
find data/plots/surgemip/<label> -newermt '<submission time>' -type f | wc -l
```

The maps appear only after the back-to-back pass, since they are submitted to
the process pool afterwards.

Deleting mid-run can leave a partially written plot, and `should_plot_station`
accepts any nonempty file, so check before trusting reuse:

```python
from pathlib import Path
from PIL import Image

for f in Path("<label directory>").rglob("*.png"):
    try:
        with Image.open(f) as im:
            im.load()
    except Exception as exc:
        print(f, exc)
```