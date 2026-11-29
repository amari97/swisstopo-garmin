"""``convert``: swissTLM3D GeoPackage (+ optional layers) -> one OSM XML file."""

from __future__ import annotations

import argparse
from pathlib import Path

from swisstopo_garmin.commands.common import DEFAULT_DEM, bbox_arg
from swisstopo_garmin.convert import convert

NAME = "convert"
HELP = "swissTLM3D GeoPackage -> OSM XML"


def add_arguments(p: argparse.ArgumentParser) -> None:
    p.add_argument("gpkg", type=Path, help="swissTLM3D GeoPackage (from the fetch command)")
    p.add_argument(
        "-o", "--out", type=Path, default=Path("data/build/tlm.osm"), help="OSM XML file"
    )
    p.add_argument(
        "--contours",
        type=int,
        metavar="METRES",
        help="also add contour lines at this interval (e.g. 20) from the local DEM",
    )
    p.add_argument(
        "--winter",
        type=Path,
        metavar="DIR",
        help="also add ski-tour and snowshoe routes from the GeoPackages in DIR",
    )
    p.add_argument(
        "--slope-classes",
        action="store_true",
        help="also add avalanche-style slope bands (30-35, 35-40, 40-45, 45-50, 50+ degrees)",
    )
    p.add_argument("--dem", type=Path, default=DEFAULT_DEM, help="swissALTIRegio GeoTIFF")
    p.add_argument(
        "--bbox", type=bbox_arg, help="LV95 min_e,min_n,max_e,max_n to restrict the area"
    )


def run(args: argparse.Namespace) -> int:
    counts = convert(
        args.gpkg,
        args.out,
        bbox=args.bbox,
        contour_interval=args.contours,
        dem=args.dem,
        winter_dir=args.winter,
        slope_classes=args.slope_classes,
    )
    for name, count in counts.items():
        print(f"{name:35s} {count:>10,}")
    return 0
