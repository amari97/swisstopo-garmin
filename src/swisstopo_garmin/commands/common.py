"""Pieces shared by several subcommands."""

from __future__ import annotations

import argparse
from pathlib import Path

from swisstopo_garmin.geometry import BBox

DEFAULT_DEM = Path("data/dem/swissaltiregio_2056_5728.tif")


def bbox_arg(value: str) -> BBox:
    """argparse type for ``min_e,min_n,max_e,max_n`` (LV95 metres)."""
    parts = [float(p) for p in value.split(",")]
    if len(parts) != 4:
        raise argparse.ArgumentTypeError("expected min_e,min_n,max_e,max_n (LV95 metres)")
    return parts[0], parts[1], parts[2], parts[3]
