"""Streams and canals: ``tlm_gewaesser_fliessgewaesser``."""

from __future__ import annotations

from collections.abc import Mapping

from swisstopo_garmin.tags.common import Tags, clean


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
    if name := clean(attrs.get("name")):
        tags["name"] = name
    return tags
