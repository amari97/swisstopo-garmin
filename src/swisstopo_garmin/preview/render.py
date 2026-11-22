"""Draw one watch-sized panel: land cover, shading, lines, then points."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import patheffects
from matplotlib.backends.backend_agg import FigureCanvasAgg
from PIL import Image

from swisstopo_garmin.garmin.style import BACKGROUND
from swisstopo_garmin.preview.hillshade import draw_hillshade
from swisstopo_garmin.preview.osmdata import Osm, Point
from swisstopo_garmin.preview.patches import polygon_patch
from swisstopo_garmin.preview.rules import (
    LINE_ORDER,
    LINE_RULES,
    LINE_STYLES,
    POLY_ORDER,
    POLY_RULES,
    POLY_STYLES,
)

PX = 260  # fenix 7 display
# Labels follow the TYP: black. Bold and a thin light halo approximate the watch's text,
# which stays readable over slope bands and hatching.
_HALO = [patheffects.withStroke(linewidth=1.6, foreground="#ffffff")]
_LABEL: dict[str, Any] = {
    "color": "black",
    "fontweight": "bold",
    "path_effects": _HALO,
    "zorder": 6,
}
# place -> (minimum resolution, font size): bigger places show earlier and larger
_PLACES = {
    "city": (18, 9.0),
    "town": (20, 8.0),
    "village": (21, 7.0),
    "hamlet": (22, 6.5),
    "locality": (23, 6.0),
}


def render_panel(
    osm: Osm,
    center: Point,
    half_m: float,
    res: int,
    dem: Path | None = None,
    px: int = PX,
) -> Image.Image:
    """Render a ``px`` x ``px`` square spanning ``2 * half_m`` metres at Garmin resolution ``res``.

    Line widths and symbols are in screen pixels, so a large ``px`` with ``half_m`` scaled to
    match shows a big area exactly as the watch would draw it, tile by tile.
    """
    lon0, lat0 = center
    kx = 111_320 * math.cos(math.radians(lat0))
    ky = 110_574

    def xy(refs: list[str]) -> list[Point]:
        return [
            ((osm.nodes[r][0] - lon0) * kx, (osm.nodes[r][1] - lat0) * ky)
            for r in refs
            if r in osm.nodes
        ]

    plt.rcParams["lines.scale_dashes"] = False
    plt.rcParams["hatch.linewidth"] = 0.8
    fig = plt.figure(figsize=(px / 100, px / 100), dpi=100)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_facecolor(BACKGROUND)
    ax.set_xlim(-half_m, half_m)
    ax.set_ylim(-half_m, half_m)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    pt = 0.72  # points per screen pixel at dpi 100

    def near(p: list[Point]) -> bool:
        """True if the shape's bounding box touches the window (vertex sampling would
        drop huge polygons, such as glaciers, that have few vertices)."""
        xs = [q[0] for q in p]
        ys = [q[1] for q in p]
        lim = half_m * 1.2
        return max(xs) >= -lim and min(xs) <= lim and max(ys) >= -lim and min(ys) <= lim

    member_ways = {r for m, _ in osm.rels for r, _ in m}
    ways = dict(enumerate(osm.ways))
    by_id = {str(i + 1): w for i, w in ways.items()}
    areas: list[tuple[str, list[Point], list[list[Point]]]] = []
    for members, tags in osm.rels:
        rule = next((r for r in POLY_RULES if r.res <= res and r.match(tags)), None)
        outer = [m for m, role in members if role == "outer"]
        if rule and outer and outer[0] in by_id:
            holes = [xy(by_id[m][0]) for m, role in members if role == "inner" and m in by_id]
            areas.append((rule.style, xy(by_id[outer[0]][0]), holes))
    for wid, (refs, tags) in by_id.items():
        if wid in member_ways:
            continue
        rule = next((r for r in POLY_RULES if r.res <= res and r.match(tags)), None)
        if rule and len(refs) >= 4 and refs[0] == refs[-1]:
            areas.append((rule.style, xy(refs), []))
    for style in POLY_ORDER:
        for name, ring, holes in areas:
            if name == style and len(ring) >= 3 and near(ring):
                ax.add_patch(polygon_patch(ring, holes, POLY_STYLES[name]))

    if dem is not None:
        draw_hillshade(ax, dem, center, half_m)

    drawn: dict[str, list[list[Point]]] = {}
    for refs, tags in osm.ways:
        if refs and refs[0] == refs[-1] and any(r.match(tags) for r in POLY_RULES):
            continue
        rule = next((r for r in LINE_RULES if r.res <= res and r.match(tags)), None)
        if rule:
            pts = xy(refs)
            if len(pts) > 1 and near(pts):
                drawn.setdefault(rule.style, []).append(pts)
    for name in LINE_ORDER:
        st = LINE_STYLES[name]
        for pts in drawn.get(name, []):
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            if st.border:
                ax.plot(
                    xs, ys, color=st.border, lw=(st.width + 2) * pt, solid_capstyle="butt", zorder=2
                )
            ls: tuple[float, tuple[float, float]] | str = (
                (0, (st.dash[0] * pt, st.dash[1] * pt)) if st.dash else "-"
            )
            ax.plot(
                xs, ys, color=st.color, lw=st.width * pt, ls=ls, solid_capstyle="butt", zorder=3
            )

    for (lon, lat), tags in osm.pois:
        x, y = (lon - lon0) * kx, (lat - lat0) * ky
        if abs(x) > half_m or abs(y) > half_m:
            continue
        place = _PLACES.get(tags.get("place", ""))
        if place is not None:
            if res >= place[0]:
                ax.annotate(
                    tags.get("name", ""), (x, y), ha="center", va="center",
                    fontsize=place[1], **_LABEL,
                )  # fmt: skip
        elif tags.get("natural") == "peak" and res >= 22:
            ax.plot(x, y, "^", color="#7a3b10", ms=4, zorder=5)
            label = f"{tags.get('name', '')} {tags.get('ele', '')}".strip()
            ax.annotate(
                label, (x, y), xytext=(3, 2), textcoords="offset pixels", fontsize=6.5, **_LABEL
            )
        elif res >= 22 and tags.get("tourism") in {"wilderness_hut", "alpine_hut"}:
            ax.plot(x, y, "s", color="#a0522d", ms=4.5, zorder=5)
            ax.annotate(
                tags.get("name", ""), (x, y), xytext=(4, -6), textcoords="offset pixels",
                fontsize=6.5, **_LABEL,
            )  # fmt: skip
        elif res >= 23 and tags.get("amenity") == "restaurant":
            ax.plot(x, y, "o", color="#a0522d", ms=3.5, zorder=5)
        elif res >= 21 and (
            tags.get("railway") == "station" or tags.get("amenity") == "ferry_terminal"
        ):
            ax.plot(x, y, "s", color="#c00", ms=4, zorder=5)
    canvas = FigureCanvasAgg(fig)
    canvas.draw()  # type: ignore[no-untyped-call]
    pixels = bytes(canvas.buffer_rgba())  # type: ignore[no-untyped-call]
    img = Image.frombuffer("RGBA", canvas.get_width_height(), pixels, "raw", "RGBA", 0, 1)
    img = img.convert("RGB")
    plt.close(fig)
    return img
