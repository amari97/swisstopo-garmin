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


# Settlement population class -> OSM place. "town" splits at 10'000 so large towns can show
# one zoom level earlier; tiny named places ("< 20": alps, hamlets, Kleine Scheidegg) are
# useful landmarks for hikers, so they stay, as localities shown only when zoomed in.
_PLACE = {
    "> 100'000": ("city", None),
    "50'000 bis 100'000": ("city", None),
    "10'000 bis 49'999": ("town", "large"),
    "2'000 bis 9'999": ("town", None),
    "1'000 bis 1'999": ("village", None),
    "100 bis 999": ("village", None),
    "50 bis 99": ("hamlet", None),
    "20 bis 49": ("hamlet", None),
    "< 20": ("locality", None),
}


def settlement_tags(attrs: Mapping[str, object]) -> Tags | None:
    """Settlement names ("Ort"). Districts inside towns are skipped: clutter on a watch."""
    if str(attrs.get("objektart")) != "Ort":
        return None
    name = clean(attrs.get("name"))
    place = _PLACE.get(str(attrs.get("einwohnerkategorie")))
    if not name or place is None:
        return None
    # multilingual names are "Biel/Bienne | Bienna": keep the first form, which fits a watch
    tags: Tags = {"place": place[0], "name": name.split(" | ")[0]}
    if place[1]:
        tags["swisstopo:size"] = place[1]
    return tags
