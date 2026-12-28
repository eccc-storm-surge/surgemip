#!/usr/bin/env python
"""Render the best-model map(s) from cached scores for quick style iteration.

The full experiment rescores gigabyte-scale ``.dat`` files before it can draw
anything. This script reuses the ``txt_scores/scores.csv`` dumped by
``save_scores_to_txt`` and caches the station coordinates next to them, so a
style tweak is a seconds-long edit-render-look cycle instead of a rerun.

Examples::

    # current best-model RMSE map with the per-station panel
    pixi run python scripts/preview_best_model_map.py --score-id rmse

    # tweak and compare variants side by side
    pixi run python scripts/preview_best_model_map.py --variant big --set score_map_marker_size=16
    pixi run python scripts/preview_best_model_map.py --variant solid --set score_map_alpha=1.0

    # several metrics at once, straight into the experiment directory
    pixi run python scripts/preview_best_model_map.py --score-id rmse sigma gamma2 --formats png,pdf

Nothing here writes the experiment's own ``map_best_model_<score>.pdf``; use
``--write-standard`` for that.
"""
import argparse
import json
import re
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import numpy as np
import pandas as pd
import cartopy.crs as ccrs
from matplotlib.figure import Figure

from surge_validation.maps import b2b_scores_scatter as maps

PROJECT_ROOT = Path(__file__).resolve().parents[3]  # src/surgemip/tools -> project root
DEFAULT_EXP_DIR = PROJECT_ROOT / ("data/plots/surgemip/SURGEMIP_TWL_GLOBAL_"
                                 "2013010100_2018123100_V9")
DEFAULT_COORDS = Path("/home/olh001/Python/surgemip/data/loadprogs/"
                      "SURGEMIP_TWL_from_CDF/merged_ECCC_GDSPS_2013-2018.dat")
COORDS_CACHE_NAME = "station_coords.csv"
_NUMBER = re.compile(r"^[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?$")


def load_scores(scores_file: Path) -> tuple[dict, list]:
    """Read the whitespace-aligned ``scores.csv`` into {stid: {label: {score: value}}}.

    The file is written by ``DataFrame.to_string``: two index columns of fixed
    width, then one right-aligned number per model. The station ID is only
    printed on the first row of each group, and a leading minus sign can eat one
    padding column, so the numeric block starts at the leftmost observed number.
    """
    lines = scores_file.read_text().splitlines()
    if len(lines) < 3:
        raise ValueError(f"{scores_file} does not look like a scores.csv dump")
    labels = [token for token in re.split(r"\s{2,}", lines[0].strip()) if token]
    if not labels:
        raise ValueError(f"cannot read model labels from the header of {scores_file}")

    data_lines = [line for line in lines[2:] if line.strip()]

    def split_at(line, offset):
        return line[:offset].split(), line[offset:].split()

    starts = []
    for line in data_lines:
        for match in re.finditer(r"\S+", line):
            if _NUMBER.match(match.group()):
                starts.append(match.start())
                break
    if not starts:
        raise ValueError(f"no numeric scores found in {scores_file}")
    offset = min(starts)

    station_to_scores = {}
    station = None
    for line in data_lines:
        index, values = split_at(line, offset)
        if len(index) not in (1, 2) or len(values) != len(labels):
            raise ValueError(f"cannot parse scores row (expected {len(labels)} values): {line!r}")
        if len(index) == 2:  # first row of a station group
            station, score = index
        else:  # station ID printed only once per group
            score = index[0]
            if station is None:
                raise ValueError(f"scores row without a station ID: {line!r}")
        # the plotters expect {station: {model_label: {score_id: value}}}
        for label, value in zip(labels, map(float, values)):
            station_to_scores.setdefault(station, {}).setdefault(label, {})[score] = value
    return station_to_scores, labels


def load_coordinates(coords_file: Path, cache_file: Path) -> pd.DataFrame:
    """Station coordinates, cached because the source ``.dat`` files are huge."""
    if cache_file.is_file() and cache_file.stat().st_mtime >= coords_file.stat().st_mtime:
        return pd.read_csv(cache_file, index_col=0, dtype={"station_id": str})
    coords = maps.get_stid_to_coord_mapping(coords_file)
    coords = coords.rename_axis("station_id").reset_index()
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    coords.to_csv(cache_file, index=False)
    return coords.set_index("station_id")


def parse_override(text: str):
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def set_nested(params: dict, key: str, value) -> None:
    keys = key.split(".")
    target = params
    for part in keys[:-1]:
        target = target.setdefault(part, {})
        if not isinstance(target, dict):
            raise ValueError(f"--set {key}={value!r} clashes with a non-dict parameter")
    target[keys[-1]] = value


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--exp-dir", type=Path, default=DEFAULT_EXP_DIR,
                        help=f"experiment directory holding txt_scores/ (default: {DEFAULT_EXP_DIR})")
    parser.add_argument("--scores", type=Path, default=None,
                        help="scores.csv to read (default: <exp-dir>/txt_scores/scores.csv)")
    parser.add_argument("--coords", type=Path, default=DEFAULT_COORDS,
                        help="data file with station IDs and coordinates")
    parser.add_argument("--coords-cache", type=Path, default=None,
                        help=f"coordinate cache (default: <scores dir>/{COORDS_CACHE_NAME})")
    parser.add_argument("--kind", nargs="+", default=["best_model"],
                        choices=["best_model", "score", "vs_ref"],
                        help="which map function to render (default: best_model)")
    parser.add_argument("--score-id", nargs="+", default=["rmse"],
                        help="scores to plot (default: rmse)")
    parser.add_argument("--variant", default="preview",
                        help="name inserted into the output file names")
    parser.add_argument("--out-name", default="{stem}_{variant}",
                        help="output name template ({stem}, {score_id}, {variant})")
    parser.add_argument("--out-dir", type=Path, default=None,
                        help="output directory (default: <exp-dir>)")
    parser.add_argument("--formats", default="png", help="comma separated png and/or pdf")
    parser.add_argument("--dpi", type=int, default=None, help="figure dpi (default: 96)")
    parser.add_argument("--transparent", action="store_true",
                        help="keep the transparent background instead of white")
    parser.add_argument("--write-standard", action="store_true",
                        help="also write the experiment's own map_best_model_<score>.pdf")
    parser.add_argument("--set", dest="overrides", action="append", default=[],
                        metavar="KEY=VALUE", help="plot parameter, e.g. "
                        "score_map_marker_size=12 or best_model_line_panel.height_ratio=1.0")
    args = parser.parse_args()

    scores_file = args.scores or args.exp_dir / "txt_scores" / "scores.csv"
    coords_cache = args.coords_cache or scores_file.parent / COORDS_CACHE_NAME
    out_dir = args.out_dir or args.exp_dir
    formats = [fmt.strip().lower() for fmt in args.formats.split(",") if fmt.strip()]
    if not set(formats) <= {"png", "pdf"}:
        parser.error("--formats only supports png and pdf")

    plot_params = {
        "score_map_projection": ccrs.Robinson(),
        "best_model_line_panel": {},
    }
    if args.dpi is not None:
        plot_params["score_map_dpi"] = args.dpi
    for override in args.overrides:
        if "=" not in override:
            parser.error(f"--set expects KEY=VALUE, got {override!r}")
        key, _, raw = override.partition("=")
        set_nested(plot_params, key.strip(), parse_override(raw.strip()))

    started = time.perf_counter()
    station_to_scores, labels = load_scores(scores_file)
    print(f"scores: {len(station_to_scores)} stations, models: {labels} "
          f"({time.perf_counter() - started:.1f}s)")
    coords = load_coordinates(args.coords, coords_cache)
    print(f"coordinates: {len(coords)} stations from {args.coords} "
          f"({time.perf_counter() - started:.1f}s)")

    written = []
    original_savefig = Figure.savefig

    def savefig(fig, path, *fig_args, **fig_kwargs):
        path = Path(path)
        stem = path.stem
        for fmt in formats:
            target = out_dir / args.out_name.format(
                stem=stem, score_id=stem.removeprefix("map_best_model_"), variant=args.variant)
            original_savefig(fig, target.with_suffix(f".{fmt}"), format=fmt,
                             **({"transparent": True} if args.transparent else {"facecolor": "white"}))
            written.append(target.with_suffix(f".{fmt}"))
        if args.write_standard:
            return original_savefig(fig, path, *fig_args, **fig_kwargs)
        return None

    try:
        original_coord_lookup = maps.get_stid_to_coord_mapping
        maps.get_stid_to_coord_mapping = lambda data_path: coords
        Figure.savefig = savefig
        data_paths = {lbl: args.coords for lbl in labels}
        for kind in args.kind:
            if kind == "best_model":
                maps.plot_best_model_maps(station_to_scores, labels, data_paths, out_dir,
                                          plot_params=plot_params, score_ids=args.score_id)
            elif kind == "score":
                maps.plot_score_maps(station_to_scores, labels, data_paths, out_dir,
                                     score_ids=args.score_id, plot_params=plot_params)
            else:
                maps.plot_score_maps_vs_ref(station_to_scores, labels, data_paths, out_dir,
                                            ref_label=labels[0], score_ids=args.score_id,
                                            plot_params=plot_params)
    finally:
        Figure.savefig = original_savefig
        maps.get_stid_to_coord_mapping = original_coord_lookup

    for path in written:
        print(f"wrote {path} ({path.stat().st_size / 1024:.0f} KiB, "
              f"{time.perf_counter() - started:.1f}s)")


if __name__ == "__main__":
    main()