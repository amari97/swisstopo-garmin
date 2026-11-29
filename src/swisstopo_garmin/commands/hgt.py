"""``hgt``: turn the DEM into .hgt tiles, which mkgmap embeds as hill shading."""

from __future__ import annotations

import argparse
from pathlib import Path

from swisstopo_garmin.commands.common import DEFAULT_DEM, bbox_arg
from swisstopo_garmin.dem.hgt import build_hgt

NAME = "hgt"
HELP = "convert the DEM to .hgt tiles for hill shading"


def add_arguments(p: argparse.ArgumentParser) -> None:
    p.add_argument("--dem", type=Path, default=DEFAULT_DEM, help="swissALTIRegio GeoTIFF")
    p.add_argument("-o", "--out-dir", type=Path, default=Path("data/hgt"), help="folder for .hgt")
    p.add_argument(
        "--bbox", type=bbox_arg, help="LV95 min_e,min_n,max_e,max_n (default: Switzerland)"
    )


def run(args: argparse.Namespace) -> int:
    for path in build_hgt(args.dem, args.out_dir, args.bbox):
        print(path)
    return 0
