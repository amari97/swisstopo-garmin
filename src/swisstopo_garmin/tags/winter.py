"""Winter routes: SAC ski-tour grades and snowshoe routes."""

from __future__ import annotations

from collections.abc import Mapping

from swisstopo_garmin.tags.common import Tags


def skitour_tags(attrs: Mapping[str, object]) -> Tags:
    """SAC ski-tour grade (1=L ... 13=SS) in three bands: easy <= WS+, moderate ZS, hard >= S-."""
    try:
        grade = float(attrs.get("difficulty"))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        grade = float("nan")
    if grade != grade:  # NaN: grade unknown
        band = "unknown"
    elif grade <= 5:
        band = "easy"
    elif grade <= 8:
        band = "moderate"
    else:
        band = "hard"
    return {"swisstopo:skitour": band}


def snowshoe_tags(_attrs: Mapping[str, object]) -> Tags:
    return {"swisstopo:snowshoe": "yes"}
