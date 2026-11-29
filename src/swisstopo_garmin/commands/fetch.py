"""``fetch``: download swisstopo's data (swissTLM3D, the DEM, or the winter routes)."""

from __future__ import annotations

import argparse
from pathlib import Path

from swisstopo_garmin.fetch import fetch, fetch_dem, fetch_winter

NAME = "fetch"
HELP = "download swisstopo data (swissTLM3D, the DEM or the winter routes)"


def add_arguments(p: argparse.ArgumentParser) -> None:
    p.add_argument(
        "-o",
        "--out-dir",
        type=Path,
        help="download folder (default: data/tlm, data/winter with --winter, data/dem with --dem)",
    )
    p.add_argument(
        "--winter",
        action="store_true",
        help="fetch ski-tour and snowshoe routes (~25 MB) instead of swissTLM3D",
    )
    p.add_argument(
        "--dem",
        action="store_true",
        help="fetch the 10 m swissALTIRegio elevation model (~10 GB) instead of swissTLM3D",
    )


def run(args: argparse.Namespace) -> int:
    if args.winter:
        print(fetch_winter(args.out_dir or Path("data/winter")))
    elif args.dem:
        print(fetch_dem(args.out_dir or Path("data/dem")))
    else:
        print(fetch(args.out_dir or Path("data/tlm")))
    return 0
