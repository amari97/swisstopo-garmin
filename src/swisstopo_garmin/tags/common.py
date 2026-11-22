"""Shared types and helpers for the tag mappings."""

from __future__ import annotations

from collections.abc import Mapping

Tags = dict[str, str]
Attrs = Mapping[str, object]

TUNNEL_KINDS = {"Tunnel", "Galerie"}


def clean(value: object) -> str:
    """Normalise an attribute to a stripped string; swissTLM3D 'no value' markers become ''."""
    if value is None:
        return ""
    s = str(value).strip()
    return "" if s.lower() in {"none", "nan", "k_w"} else s
