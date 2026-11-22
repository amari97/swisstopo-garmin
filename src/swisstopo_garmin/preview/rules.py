"""Which style a feature gets at which zoom: the preview's copy of the mkgmap rules."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from swisstopo_garmin.garmin.style import LINES, POLYGONS
from swisstopo_garmin.preview.osmdata import Tags

LINE_STYLES = {s.name: s for s in LINES}
POLY_STYLES = {s.name: s for s in POLYGONS}


@dataclass(frozen=True)
class Rule:
    style: str
    res: int  # visible when the view's resolution >= res
    match: Callable[[Tags], bool]


def _t(tags: Tags, key: str, *vals: str) -> bool:
    return tags.get(key) in vals


LINE_RULES: tuple[Rule, ...] = (
    Rule("contour_major", 20, lambda t: _t(t, "contour_ext", "elevation_major")),
    Rule("contour_medium", 22, lambda t: _t(t, "contour_ext", "elevation_medium")),
    Rule("contour_minor", 23, lambda t: _t(t, "contour_ext", "elevation_minor")),
    Rule("stream", 22, lambda t: "waterway" in t),
    Rule("ferry", 20, lambda t: _t(t, "route", "ferry")),
    Rule(
        "rail_tunnel",
        22,
        lambda t: _t(t, "railway", "rail", "narrow_gauge", "funicular") and "tunnel" in t,
    ),
    Rule("rail", 19, lambda t: _t(t, "railway", "rail", "narrow_gauge", "funicular")),
    Rule("rail", 22, lambda t: _t(t, "railway", "tram", "subway")),
    Rule("motorway", 18, lambda t: _t(t, "highway", "motorway")),
    Rule("trunk", 18, lambda t: _t(t, "highway", "trunk")),
    Rule("primary", 18, lambda t: _t(t, "highway", "primary")),
    Rule("secondary", 19, lambda t: _t(t, "highway", "secondary")),
    Rule("tertiary", 20, lambda t: _t(t, "highway", "tertiary")),
    Rule("minor_road", 21, lambda t: _t(t, "highway", "unclassified")),
    Rule("minor_road", 22, lambda t: _t(t, "highway", "residential")),
    Rule("service", 23, lambda t: _t(t, "highway", "service")),
    Rule("ramp", 21, lambda t: _t(t, "highway", "motorway_link")),
    Rule("track", 21, lambda t: _t(t, "highway", "track") and "sac_scale" not in t),
    Rule("path", 22, lambda t: _t(t, "highway", "path", "steps") and "sac_scale" not in t),
    Rule("trail_hiking", 20, lambda t: _t(t, "sac_scale", "hiking")),
    Rule("trail_mountain", 20, lambda t: _t(t, "sac_scale", "mountain_hiking")),
    Rule("trail_alpine", 20, lambda t: _t(t, "sac_scale", "demanding_alpine_hiking")),
    Rule("aerialway", 20, lambda t: "aerialway" in t),
    Rule("ski_hard", 20, lambda t: _t(t, "swisstopo:skitour", "hard")),
    Rule("ski_moderate", 20, lambda t: _t(t, "swisstopo:skitour", "moderate")),
    Rule("ski_easy", 20, lambda t: _t(t, "swisstopo:skitour", "easy", "unknown")),
    Rule("snowshoe", 21, lambda t: _t(t, "swisstopo:snowshoe", "yes")),
)
POLY_RULES: tuple[Rule, ...] = (
    Rule("water", 18, lambda t: _t(t, "natural", "water")),
    Rule("glacier", 18, lambda t: _t(t, "natural", "glacier")),
    Rule("wetland", 21, lambda t: _t(t, "natural", "wetland")),
    Rule("forest", 20, lambda t: _t(t, "landuse", "forest")),
    Rule("scrub", 21, lambda t: _t(t, "natural", "scrub")),
    Rule("rock", 20, lambda t: _t(t, "natural", "bare_rock")),
    Rule("scree", 20, lambda t: _t(t, "natural", "scree")),
    Rule("slope_30", 20, lambda t: _t(t, "swisstopo:slope", "30")),
    Rule("slope_35", 20, lambda t: _t(t, "swisstopo:slope", "35")),
    Rule("slope_40", 20, lambda t: _t(t, "swisstopo:slope", "40")),
    Rule("slope_45", 20, lambda t: _t(t, "swisstopo:slope", "45")),
    Rule("slope_50", 20, lambda t: _t(t, "swisstopo:slope", "50")),
    Rule("building", 24, lambda t: "building" in t),
)
POLY_ORDER = [
    "scrub", "forest", "wetland", "scree", "rock", "glacier", "water",
    "slope_30", "slope_35", "slope_40", "slope_45", "slope_50", "building",
]  # fmt: skip
LINE_ORDER = [
    "contour_minor", "contour_medium", "contour_major", "stream", "ferry", "rail_tunnel", "rail",
    "service", "minor_road", "tertiary", "secondary", "primary", "ramp", "trunk", "motorway",
    "track", "path",
    "aerialway", "snowshoe", "ski_easy", "ski_moderate", "ski_hard",
    "trail_hiking", "trail_mountain", "trail_alpine",
]  # fmt: skip
