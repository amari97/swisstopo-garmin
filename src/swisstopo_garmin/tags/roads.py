"""Roads and trails: swissTLM3D ``tlm_strassen_strasse`` -> OSM highway tags."""

from __future__ import annotations

from collections.abc import Mapping

from swisstopo_garmin.tags.common import TUNNEL_KINDS, Tags, clean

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
    elif construction in TUNNEL_KINDS:
        tags["tunnel"] = "yes"
    elif construction == "Furt":
        tags["ford"] = "yes"
    if (layer := attrs.get("stufe")) not in (None, 0, "0") and (
        "bridge" in tags or "tunnel" in tags
    ):
        tags["layer"] = str(layer)
    if name := clean(attrs.get("name") or attrs.get("strassenname")):
        tags["name"] = name
    return tags
