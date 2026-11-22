"""Translate swissTLM3D attributes into OSM-style tags understood by mkgmap styles."""

from __future__ import annotations

import contextlib
import re
from collections.abc import Mapping

Tags = dict[str, str]

_ROAD: dict[str, Tags] = {
    "Autobahn": {"highway": "motorway"},
    "Autostrasse": {"highway": "trunk"},
    "10m Strasse": {"highway": "tertiary"},
    "8m Strasse": {"highway": "tertiary"},
    "6m Strasse": {"highway": "unclassified"},
    "4m Strasse": {"highway": "residential"},
    "3m Strasse": {"highway": "service"},
    "Verbindung": {"highway": "service"},
    "Einfahrt": {"highway": "motorway_link"},
    "Ausfahrt": {"highway": "motorway_link"},
    "Dienstzufahrt": {"highway": "service", "access": "private"},
    "Zufahrt": {"highway": "service"},
    "Raststaette": {"highway": "service"},
    "Platz": {"highway": "service"},
    "Markierte Spur": {"highway": "path", "trail_visibility": "intermediate"},
    "1m Weg": {"highway": "path"},
    "1m Wegfragment": {"highway": "path", "trail_visibility": "bad"},
    "2m Weg": {"highway": "track"},
    "2m Wegfragment": {"highway": "track", "trail_visibility": "bad"},
    "Klettersteig": {
        "highway": "path",
        "via_ferrata_scale": "3",
        "sac_scale": "demanding_alpine_hiking",
    },
    "Faehre": {"route": "ferry"},
}
_SIGNIFICANT_WIDTHS = {"10m Strasse", "8m Strasse", "6m Strasse", "4m Strasse"}
_SIGNIFICANCE = {"Durchgangsstrasse": "primary", "Verbindungsstrasse": "secondary"}
# Present in the data but not worth carrying to the watch.
_ROAD_SKIP = {"Autozug"}

_SAC = {
    "Wanderweg": "hiking",
    "Bergwanderweg": "mountain_hiking",
    "Alpinwanderweg": "demanding_alpine_hiking",
}

_BRIDGE = {
    "Bruecke",
    "Bruecke mit Treppe",
    "Gedeckte Bruecke",
    "Bruecke mit Galerie",
    "Steg",
    "Staumauer, Wehr",
    "Staudamm",
}
_TUNNEL = {"Tunnel", "Galerie"}


def road_tags(attrs: Mapping[str, object]) -> Tags | None:
    """Tags for a ``tlm_strassen_strasse`` row, or ``None`` to drop it."""
    kind = str(attrs.get("objektart"))
    if kind in _ROAD_SKIP or kind not in _ROAD:
        return None
    tags = dict(_ROAD[kind])
    # Traffic significance beats width: through roads are the yellow main roads on swisstopo maps.
    if kind in _SIGNIFICANT_WIDTHS:
        rank = _SIGNIFICANCE.get(str(attrs.get("verkehrsbedeutung")))
        if rank:
            tags["highway"] = rank
    hw = tags.get("highway")

    if (sac := _SAC.get(str(attrs.get("wanderwege")))) and "sac_scale" not in tags:
        tags["sac_scale"] = sac
        if hw in {"service", "track", "unclassified", "residential"}:
            tags["foot"] = "designated"
    if hw == "track":
        tags["tracktype"] = "grade1" if attrs.get("belagsart") == "Hart" else "grade3"
    if attrs.get("befahrbarkeit") == "Falsch" and hw not in {"path", None}:
        tags["motor_vehicle"] = "no"
    if attrs.get("belagsart") == "Hart" and hw in {"path", "service", "track"}:
        tags["surface"] = "paved"

    construction = str(attrs.get("kunstbaute"))
    if "Treppe" in construction:
        tags["highway"] = "steps"
    if construction in _BRIDGE or "Bruecke" in construction:
        tags["bridge"] = "yes"
    elif construction in _TUNNEL:
        tags["tunnel"] = "yes"
    elif construction == "Furt":
        tags["ford"] = "yes"
    if (layer := attrs.get("stufe")) not in (None, 0, "0") and (
        "bridge" in tags or "tunnel" in tags
    ):
        tags["layer"] = str(layer)
    if name := _clean(attrs.get("name") or attrs.get("strassenname")):
        tags["name"] = name
    return tags


_LANDCOVER: dict[str, Tags] = {
    "Wald": {"landuse": "forest"},
    "Wald offen": {"landuse": "forest"},
    "Gebueschwald": {"natural": "scrub"},
    "Gehoelzflaeche": {"natural": "scrub"},
    "Fels": {"natural": "bare_rock"},
    "Felsbloecke": {"natural": "bare_rock"},
    "Fels locker": {"natural": "scree"},
    "Felsbloecke locker": {"natural": "scree"},
    "Lockergestein": {"natural": "scree"},
    "Lockergestein locker": {"natural": "scree"},
    "Gletscher": {"natural": "glacier"},
    "Schneefeld Toteis": {"natural": "glacier"},
    "Stehende Gewaesser": {"natural": "water"},
    "Fliessgewaesser": {"natural": "water", "water": "river"},
    "Feuchtgebiet": {"natural": "wetland"},
}


def landcover_tags(attrs: Mapping[str, object]) -> Tags | None:
    return dict(t) if (t := _LANDCOVER.get(str(attrs.get("objektart")))) else None


def waterway_tags(attrs: Mapping[str, object]) -> Tags | None:
    """Surface streams and canals only: ~26% of the stream segments run underground."""
    if str(attrs.get("verlauf")) not in {"Oberirdisch", "Wasserfall"}:
        return None
    kind = str(attrs.get("objektart"))
    if kind == "Fliessgewaesser":
        tags: Tags = {"waterway": "stream"}
    elif kind == "Bisse Suone":
        tags = {"waterway": "canal"}
    else:  # Trockenrinne, Seeachse, pipes: not useful on a watch
        return None
    if name := _clean(attrs.get("name")):
        tags["name"] = name
    return tags


_AERIALWAY = {
    "Luftseilbahn": "cable_car",
    "Gondelbahn": "gondola",
    "Sesselbahn": "chair_lift",
    "Skilift": "drag_lift",
    "Lift": "drag_lift",
    "Transportseil": "goods",
}


def aerialway_tags(attrs: Mapping[str, object]) -> Tags | None:
    kind = _AERIALWAY.get(str(attrs.get("objektart")))
    if kind is None or attrs.get("ausser_betrieb") in ("Wahr", True, 1):
        return None
    tags = {"aerialway": kind}
    if name := _clean(attrs.get("name")):
        tags["name"] = name
    return tags


def railway_tags(attrs: Mapping[str, object]) -> Tags | None:
    if attrs.get("ausser_betrieb") in ("Wahr", True, 1):
        return None
    mode = attrs.get("verkehrsmittel")
    if mode == "Tram":
        rail = "tram"
    elif mode == "Metro":
        rail = "subway"
    elif attrs.get("standseilbahn") in ("Wahr", True, 1):
        rail = "funicular"
    elif attrs.get("objektart") in {"Schmalspur", "Kleinbahn"}:
        rail = "narrow_gauge"
    else:
        rail = "rail"
    tags = {"railway": rail}
    if str(attrs.get("kunstbaute")) in _TUNNEL:
        tags["tunnel"] = "yes"
    elif "Bruecke" in str(attrs.get("kunstbaute")):
        tags["bridge"] = "yes"
    if name := _clean(attrs.get("name")):
        tags["name"] = name
    return tags


_PEAK = {"Hauptgipfel", "Gipfel", "Alpiner Gipfel", "Huegel", "Haupthuegel", "Felskopf"}


def name_point_tags(attrs: Mapping[str, object]) -> Tags | None:
    kind = str(attrs.get("objektart"))
    name = _clean(attrs.get("name"))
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
    if name := _clean(attrs.get("name")):
        out["name"] = name
    return out


_STOP = {
    "Haltestelle Bahn": {"railway": "station"},
    "Haltestelle Schiff": {"amenity": "ferry_terminal"},
}  # bus stops and lift stations are left out: too dense for a watch screen


def stop_tags(attrs: Mapping[str, object]) -> Tags | None:
    tags = _STOP.get(str(attrs.get("objektart")))
    if tags is None:
        return None
    out = dict(tags)
    if name := _clean(attrs.get("name")):
        out["name"] = name
    return out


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
    name = _clean(attrs.get("name"))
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


def _clean(value: object) -> str:
    if value is None:
        return ""
    s = str(value).strip()
    return "" if s.lower() in {"none", "nan", "k_w"} else s
