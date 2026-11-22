"""Rail, lifts and stops: ``tlm_oev_*``."""

from __future__ import annotations

from collections.abc import Mapping

from swisstopo_garmin.tags.common import TUNNEL_KINDS, Tags, clean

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
    if name := clean(attrs.get("name")):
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
    if str(attrs.get("kunstbaute")) in TUNNEL_KINDS:
        tags["tunnel"] = "yes"
    elif "Bruecke" in str(attrs.get("kunstbaute")):
        tags["bridge"] = "yes"
    if name := clean(attrs.get("name")):
        tags["name"] = name
    return tags


_STOP = {
    "Haltestelle Bahn": {"railway": "station"},
    "Haltestelle Schiff": {"amenity": "ferry_terminal"},
}  # bus stops and lift stations are left out: too dense for a watch screen


def stop_tags(attrs: Mapping[str, object]) -> Tags | None:
    tags = _STOP.get(str(attrs.get("objektart")))
    if tags is None:
        return None
    out = dict(tags)
    if name := clean(attrs.get("name")):
        out["name"] = name
    return out
