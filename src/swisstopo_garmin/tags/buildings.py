"""Buildings, plus the huts and inns hikers care about."""

from __future__ import annotations

import re
from collections.abc import Mapping

from swisstopo_garmin.tags.common import Tags, clean

_BUILDING_SKIP = {"Lagertank", "Flugdach", "Im Bau", "Mauer gross", "Treibhaus"}


def building_tags(attrs: Mapping[str, object]) -> Tags | None:
    if str(attrs.get("objektart")) in _BUILDING_SKIP:
        return None
    return {"building": "yes"}


_HUT_WORD = re.compile(r"h[uü]e?tte|cabane|capanna|rifugio|chamona|bivacco|berghaus", re.IGNORECASE)
_CLUB_SUFFIX = re.compile(r"\b(SAC|CAS|CAI|AACB|DAV|OeAV|ÖAV|LAV|CAF|TCS)\b")


def building_poi_tags(attrs: Mapping[str, object]) -> Tags | None:
    """Named points for buildings hikers care about (huts, inns, lookout towers)."""
    use = str(attrs.get("nutzung") or "")
    name = clean(attrs.get("name"))
    is_hut = bool(_HUT_WORD.search(name))
    if "Schutzhuette" in use:
        tags: Tags = {"tourism": "wilderness_hut"}
    elif "Gasthof abgelegen" in use:
        # a remote inn; many are mountain huts (e.g. "Spitzmeilenhütte SAC")
        tags = {"tourism": "alpine_hut"} if is_hut else {"amenity": "restaurant"}
    elif "Aussichtsturm" in use:
        tags = {"tourism": "viewpoint"}
    elif not use and is_hut and _CLUB_SUFFIX.search(name):
        tags = {"tourism": "alpine_hut"}  # club huts without a use classification
    else:
        return None
    if name:
        tags["name"] = name
    return tags
