"""Named points: summits, passes and single objects."""

from __future__ import annotations

import contextlib
from collections.abc import Mapping

from swisstopo_garmin.tags.common import Tags, clean

_PEAK = {"Hauptgipfel", "Gipfel", "Alpiner Gipfel", "Huegel", "Haupthuegel", "Felskopf"}


def name_point_tags(attrs: Mapping[str, object]) -> Tags | None:
    kind = str(attrs.get("objektart"))
    name = clean(attrs.get("name"))
    if not name:
        return None
    if kind in _PEAK:
        tags: Tags = {"natural": "peak", "name": name}
    elif kind in {"Pass", "Strassenpass"}:
        tags = {"mountain_pass": "yes", "name": name}
    else:
        return None
    if (h := attrs.get("hoehe")) not in (None, ""):
        with contextlib.suppress(TypeError, ValueError):
            tags["ele"] = str(round(float(h)))  # type: ignore[arg-type]
    return tags


_POI = {
    "Gipfelkreuz": {"summit:cross": "yes"},
    "Wasserfall": {"waterway": "waterfall"},
    "Quelle": {"natural": "spring"},
    "Brunnen": {"amenity": "drinking_water"},
    "Grotte, Hoehle": {"natural": "cave_entrance"},
}


def poi_tags(attrs: Mapping[str, object]) -> Tags | None:
    tags = _POI.get(str(attrs.get("objektart")))
    if tags is None:
        return None
    out = dict(tags)
    if name := clean(attrs.get("name")):
        out["name"] = name
    return out
