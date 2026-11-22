"""Read the converted OSM XML into plain structures for drawing."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

Tags = dict[str, str]
Point = tuple[float, float]


@dataclass
class Osm:
    nodes: dict[str, Point]
    ways: list[tuple[list[str], Tags]]
    rels: list[tuple[list[tuple[str, str]], Tags]]
    pois: list[tuple[Point, Tags]]


def load(path: Path, window: tuple[float, float, float, float]) -> Osm:
    w, s, e, n = window
    nodes: dict[str, Point] = {}
    ways: list[tuple[list[str], Tags]] = []
    rels: list[tuple[list[tuple[str, str]], Tags]] = []
    pois: list[tuple[Point, Tags]] = []
    for _, el in ET.iterparse(path):
        if el.tag not in {"node", "way", "relation"}:
            continue  # children are read with their parent; clearing them early drops attributes
        if el.tag == "node":
            lon, lat = float(el.get("lon", 0)), float(el.get("lat", 0))
            nodes[el.get("id", "")] = (lon, lat)
            tags = {t.get("k", ""): t.get("v", "") for t in el.findall("tag")}
            if tags and w <= lon <= e and s <= lat <= n:
                pois.append(((lon, lat), tags))
        elif el.tag == "way":
            refs = [nd.get("ref", "") for nd in el.findall("nd")]
            ways.append((refs, {t.get("k", ""): t.get("v", "") for t in el.findall("tag")}))
        elif el.tag == "relation":
            members = [(m.get("ref", ""), m.get("role", "")) for m in el.findall("member")]
            rels.append((members, {t.get("k", ""): t.get("v", "") for t in el.findall("tag")}))
        el.clear()
    return Osm(nodes, ways, rels, pois)
