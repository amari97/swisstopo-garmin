"""Land cover polygons: ``tlm_bb_bodenbedeckung``."""

from __future__ import annotations

from collections.abc import Mapping

from swisstopo_garmin.tags.common import Tags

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
