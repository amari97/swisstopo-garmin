"""``build``: OSM XML -> split into tiles -> compile a Garmin ``gmapsupp.img``."""

from __future__ import annotations

import argparse
from pathlib import Path

from swisstopo_garmin.garmin.mkgmap import compile_map, split

NAME = "build"
HELP = "OSM XML -> split tiles -> gmapsupp.img"


def add_arguments(p: argparse.ArgumentParser) -> None:
    p.add_argument(
        "osm",
        type=Path,
        nargs="?",
        default=Path("data/build/tlm.osm"),
        help="OSM XML (from convert)",
    )
    p.add_argument(
        "-o",
        "--out",
        type=Path,
        default=Path("data/out/swisstopo_tlm.img"),
        help="map file to write",
    )
    p.add_argument("--heap-mb", type=int, default=5500, help="Java heap for splitter and mkgmap")
    p.add_argument("--dem-dir", type=Path, help="folder of .hgt tiles: embeds DEM for hill shading")
    p.add_argument(
        "--copyright",
        help="credit stored in the map and shown on the device; use it if you share the map",
    )


def run(args: argparse.Namespace) -> int:
    work = args.osm.parent
    template = split(args.osm, work / "split", heap_mb=args.heap_mb)
    img = compile_map(
        template,
        work / "mk",
        heap_mb=args.heap_mb,
        dem_dir=args.dem_dir,
        copyright_message=args.copyright,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(img.read_bytes())
    print(f"{args.out}  {args.out.stat().st_size / 1e6:.0f} MB")
    return 0
