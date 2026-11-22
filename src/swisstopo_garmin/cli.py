"""Command-line interface."""

from __future__ import annotations

import argparse
import logging
from collections.abc import Sequence
from pathlib import Path

from swisstopo_garmin.build import compile_map, split
from swisstopo_garmin.convert import BBox, convert
from swisstopo_garmin.fetch import fetch, fetch_dem, fetch_winter
from swisstopo_garmin.hgt import build_hgt

DEFAULT_DEM = Path("data/dem/swissaltiregio_2056_5728.tif")


def _bbox(value: str) -> BBox:
    parts = [float(p) for p in value.split(",")]
    if len(parts) != 4:
        raise argparse.ArgumentTypeError("expected min_e,min_n,max_e,max_n (LV95 metres)")
    return parts[0], parts[1], parts[2], parts[3]


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="swisstopo-garmin", description=__doc__)
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="command", required=True)
    c = sub.add_parser("convert", help="swissTLM3D GeoPackage -> OSM XML")
    c.add_argument("gpkg", type=Path)
    c.add_argument("-o", "--out", type=Path, default=Path("data/build/tlm.osm"))
    c.add_argument(
        "--contours",
        type=int,
        metavar="METRES",
        help="also add contour lines at this interval (e.g. 20) from the local DEM",
    )
    c.add_argument(
        "--winter",
        type=Path,
        metavar="DIR",
        help="also add ski-tour and snowshoe routes from the GeoPackages in DIR",
    )
    c.add_argument(
        "--slope-classes",
        action="store_true",
        help="also add avalanche-style slope bands (30-35, 35-40, 40-45, >45 degrees)",
    )
    c.add_argument(
        "--cliffs",
        type=float,
        metavar="DEGREES",
        help="also add steep-terrain zones where the slope is at least this (e.g. 50)",
    )
    c.add_argument("--dem", type=Path, default=DEFAULT_DEM, help="swissALTIRegio GeoTIFF")
    c.add_argument("--bbox", type=_bbox, help="LV95 min_e,min_n,max_e,max_n to restrict the area")
    f = sub.add_parser("fetch", help="download the latest swissTLM3D GeoPackage")
    f.add_argument("-o", "--out-dir", type=Path, default=None)
    f.add_argument(
        "--winter",
        action="store_true",
        help="fetch ski-tour and snowshoe routes (~25 MB) instead of swissTLM3D",
    )
    f.add_argument(
        "--dem",
        action="store_true",
        help="fetch the 10 m swissALTIRegio elevation model (~10 GB) instead of swissTLM3D",
    )
    v = sub.add_parser("preview", help="render watch-sized previews of an OSM file")
    v.add_argument("osm", type=Path)
    v.add_argument("--dem", type=Path, help="DEM GeoTIFF: adds hill shading to the preview")
    v.add_argument("--lon", type=float, default=9.8355)
    v.add_argument("--lat", type=float, default=46.8003)
    v.add_argument("-o", "--out", type=Path, default=Path("data/out/preview.png"))
    g = sub.add_parser("hgt", help="convert the DEM to .hgt tiles for hill shading")
    g.add_argument("--dem", type=Path, default=DEFAULT_DEM)
    g.add_argument("-o", "--out-dir", type=Path, default=Path("data/hgt"))
    g.add_argument("--bbox", type=_bbox, help="LV95 min_e,min_n,max_e,max_n (default: Switzerland)")
    b = sub.add_parser("build", help="OSM XML -> split tiles -> gmapsupp.img")
    b.add_argument("osm", type=Path, nargs="?", default=Path("data/build/tlm.osm"))
    b.add_argument("-o", "--out", type=Path, default=Path("data/out/swisstopo_tlm.img"))
    b.add_argument("--heap-mb", type=int, default=5500)
    b.add_argument("--dem-dir", type=Path, help="folder of .hgt tiles: embeds DEM for hill shading")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    if args.command == "fetch":
        if args.winter:
            print(fetch_winter(args.out_dir or Path("data/winter")))
        elif args.dem:
            print(fetch_dem(args.out_dir or Path("data/dem")))
        else:
            print(fetch(args.out_dir or Path("data/tlm")))
    elif args.command == "hgt":
        for path in build_hgt(args.dem, args.out_dir, args.bbox):
            print(path)
    elif args.command == "preview":
        from swisstopo_garmin.preview import render_views

        print(render_views(args.osm, (args.lon, args.lat), args.out, dem=args.dem))
    elif args.command == "build":
        work = args.osm.parent
        template = split(args.osm, work / "split", heap_mb=args.heap_mb)
        img = compile_map(template, work / "mk", heap_mb=args.heap_mb, dem_dir=args.dem_dir)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_bytes(img.read_bytes())
        print(f"{args.out}  {args.out.stat().st_size / 1e6:.0f} MB")
    elif args.command == "convert":
        counts = convert(
            args.gpkg,
            args.out,
            bbox=args.bbox,
            contour_interval=args.contours,
            dem=args.dem,
            cliff_slope=args.cliffs,
            winter_dir=args.winter,
            slope_classes=args.slope_classes,
        )
        for name, count in counts.items():
            print(f"{name:35s} {count:>10,}")
    return 0
