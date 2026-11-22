"""``preview``: render watch-sized previews (needs the ``preview`` extra: matplotlib, Pillow)."""

from __future__ import annotations

import argparse
from pathlib import Path

NAME = "preview"
HELP = "render watch-sized previews of an OSM file"


def add_arguments(p: argparse.ArgumentParser) -> None:
    p.add_argument("osm", type=Path)
    p.add_argument("--dem", type=Path, help="DEM GeoTIFF: adds hill shading to the preview")
    p.add_argument("--lon", type=float, default=9.8355)
    p.add_argument("--lat", type=float, default=46.8003)
    p.add_argument("-o", "--out", type=Path, default=Path("data/out/preview.png"))


def run(args: argparse.Namespace) -> int:
    from swisstopo_garmin.preview import render_views  # heavy, optional dependencies

    print(render_views(args.osm, (args.lon, args.lat), args.out, dem=args.dem))
    return 0
