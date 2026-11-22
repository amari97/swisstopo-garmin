"""Render watch-sized previews (260x260 px) of the converted OSM data.

This reproduces the *intent* of the style (same colours, pixel widths and
zoom-visibility thresholds as ``style.py`` and ``style/swisstopo/*``). It is not
Garmin's renderer, so treat it as a close approximation.
"""

from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.axes import Axes
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MplPath
from PIL import Image, ImageDraw
from pyproj import Transformer
from rasterio.windows import from_bounds

from swisstopo_garmin.shading import hillshade
from swisstopo_garmin.style import BACKGROUND, LINES, POLYGONS, PolygonStyle

Tags = dict[str, str]
Point = tuple[float, float]
PX = 260  # fenix 7 display
_TO_LV95 = Transformer.from_crs(4326, 2056, always_xy=True)
_LINE = {s.name: s for s in LINES}
_POLY = {s.name: s for s in POLYGONS}


@dataclass(frozen=True)
class Rule:
    style: str
    res: int  # visible when the view's resolution >= res
    match: Callable[[Tags], bool]


def _t(tags: Tags, key: str, *vals: str) -> bool:
    return tags.get(key) in vals


LINE_RULES: tuple[Rule, ...] = (
    Rule("contour_major", 20, lambda t: _t(t, "contour_ext", "elevation_major")),
    Rule("contour_medium", 22, lambda t: _t(t, "contour_ext", "elevation_medium")),
    Rule("contour_minor", 23, lambda t: _t(t, "contour_ext", "elevation_minor")),
    Rule("stream", 22, lambda t: "waterway" in t),
    Rule("ferry", 20, lambda t: _t(t, "route", "ferry")),
    Rule("rail", 19, lambda t: _t(t, "railway", "rail", "narrow_gauge", "funicular")),
    Rule("rail", 22, lambda t: _t(t, "railway", "tram", "subway")),
    Rule("motorway", 18, lambda t: _t(t, "highway", "motorway")),
    Rule("trunk", 18, lambda t: _t(t, "highway", "trunk")),
    Rule("primary", 18, lambda t: _t(t, "highway", "primary")),
    Rule("secondary", 19, lambda t: _t(t, "highway", "secondary")),
    Rule("tertiary", 20, lambda t: _t(t, "highway", "tertiary")),
    Rule("minor_road", 21, lambda t: _t(t, "highway", "unclassified")),
    Rule("minor_road", 22, lambda t: _t(t, "highway", "residential")),
    Rule("service", 23, lambda t: _t(t, "highway", "service")),
    Rule("ramp", 21, lambda t: _t(t, "highway", "motorway_link")),
    Rule("track", 21, lambda t: _t(t, "highway", "track") and "sac_scale" not in t),
    Rule("path", 22, lambda t: _t(t, "highway", "path", "steps") and "sac_scale" not in t),
    Rule("trail_hiking", 20, lambda t: _t(t, "sac_scale", "hiking")),
    Rule("trail_mountain", 20, lambda t: _t(t, "sac_scale", "mountain_hiking")),
    Rule("trail_alpine", 20, lambda t: _t(t, "sac_scale", "demanding_alpine_hiking")),
    Rule("aerialway", 20, lambda t: "aerialway" in t),
    Rule("ski_hard", 20, lambda t: _t(t, "swisstopo:skitour", "hard")),
    Rule("ski_moderate", 20, lambda t: _t(t, "swisstopo:skitour", "moderate")),
    Rule("ski_easy", 20, lambda t: _t(t, "swisstopo:skitour", "easy", "unknown")),
    Rule("snowshoe", 21, lambda t: _t(t, "swisstopo:snowshoe", "yes")),
)
POLY_RULES: tuple[Rule, ...] = (
    Rule("water", 18, lambda t: _t(t, "natural", "water")),
    Rule("glacier", 18, lambda t: _t(t, "natural", "glacier")),
    Rule("wetland", 21, lambda t: _t(t, "natural", "wetland")),
    Rule("forest", 20, lambda t: _t(t, "landuse", "forest")),
    Rule("scrub", 21, lambda t: _t(t, "natural", "scrub")),
    Rule("rock", 20, lambda t: _t(t, "natural", "bare_rock")),
    Rule("scree", 20, lambda t: _t(t, "natural", "scree")),
    Rule("slope_30", 20, lambda t: _t(t, "swisstopo:slope", "30")),
    Rule("slope_35", 20, lambda t: _t(t, "swisstopo:slope", "35")),
    Rule("slope_40", 20, lambda t: _t(t, "swisstopo:slope", "40")),
    Rule("slope_45", 20, lambda t: _t(t, "swisstopo:slope", "45")),
    Rule("slope_50", 20, lambda t: _t(t, "swisstopo:slope", "50")),
    Rule("building", 24, lambda t: "building" in t),
)
POLY_ORDER = [
    "scrub", "forest", "wetland", "scree", "rock", "glacier", "water",
    "slope_30", "slope_35", "slope_40", "slope_45", "slope_50", "building",
]  # fmt: skip
LINE_ORDER = [
    "contour_minor", "contour_medium", "contour_major", "stream", "ferry", "rail", "service",
    "minor_road", "tertiary", "secondary", "primary", "ramp", "trunk", "motorway", "track", "path",
    "aerialway", "snowshoe", "ski_easy", "ski_moderate", "ski_hard",
    "trail_hiking", "trail_mountain", "trail_alpine",
]  # fmt: skip


def _draw_hillshade(ax: Axes, dem: Path, center: Point, half_m: float) -> None:
    """Translucent shading from the 10 m DEM: shadows darken, sunlit slopes lighten a little."""
    cx, cy = _TO_LV95.transform(*center)
    margin = half_m * 1.05
    with rasterio.open(dem) as ds:
        win = from_bounds(cx - margin, cy - margin, cx + margin, cy + margin, ds.transform)
        z = ds.read(1, window=win, boundless=True, fill_value=np.nan).astype("float64")
        step = float(ds.res[0])
        nodata = ds.nodata
    z[z < -1000] = np.nan
    if nodata is not None:
        z[z == nodata] = np.nan
    if np.isnan(z).all():
        return
    z = np.where(np.isnan(z), np.nanmean(z), z)
    delta = hillshade(z, step) - math.sin(math.radians(45.0))  # 0 on flat ground
    rgba = np.zeros((*z.shape, 4))
    shadow = delta < 0
    rgba[shadow, :3] = (0.16, 0.22, 0.35)  # cool blue-grey shadows, as on swisstopo maps
    rgba[shadow, 3] = np.clip(-delta[shadow] * 0.95, 0.0, 0.42)
    rgba[~shadow, :3] = 1.0
    rgba[~shadow, 3] = np.clip(delta[~shadow] * 0.8, 0.0, 0.28)  # white where lit
    ax.imshow(
        rgba,
        extent=(-margin, margin, -margin, margin),
        origin="upper",
        interpolation="bilinear",
        zorder=1.5,
        aspect="auto",
    )


def _signed_area(ring: list[Point]) -> float:
    return 0.5 * sum(
        x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1], strict=False)
    )


def _polygon_patch(ring: list[Point], holes: list[list[Point]], style: PolygonStyle) -> PathPatch:
    """Polygon with real cut-out holes (outer ring CCW, holes CW)."""
    rings = [ring if _signed_area(ring) > 0 else ring[::-1]]
    rings += [h if _signed_area(h) < 0 else h[::-1] for h in holes if len(h) >= 3]
    verts: list[Point] = []
    codes: list[int] = []
    for r in rings:
        verts += [*r, r[0]]
        codes += [
            int(MplPath.MOVETO),
            *([int(MplPath.LINETO)] * (len(r) - 1)),
            int(MplPath.CLOSEPOLY),
        ]
    path = MplPath(verts, codes)
    if style.hatch:
        return PathPatch(path, fill=False, hatch="////", ec=style.hatch, lw=0)
    if style.stipple:  # the device draws a dotted fill; at this size it reads as a tint
        return PathPatch(path, fc=style.stipple, ec="none", lw=0, alpha=style.coverage / 100)
    assert style.fill is not None
    return PathPatch(path, fc=style.fill, ec="none", lw=0)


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


def _render(
    osm: Osm, center: Point, half_m: float, res: int, dem: Path | None = None
) -> Image.Image:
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
    fig = plt.figure(figsize=(PX / 100, PX / 100), dpi=100)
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
                ax.add_patch(_polygon_patch(ring, holes, _POLY[name]))

    if dem is not None:
        _draw_hillshade(ax, dem, center, half_m)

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
        st = _LINE[name]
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
        if tags.get("natural") == "peak" and res >= 22:
            ax.plot(x, y, "^", color="#7a3b10", ms=4, zorder=5)
            label = f"{tags.get('name', '')} {tags.get('ele', '')}".strip()
            ax.annotate(
                label,
                (x, y),
                xytext=(3, 2),
                textcoords="offset pixels",
                fontsize=5.5,
                color="#5a2d0c",
            )
        elif res >= 22 and tags.get("tourism") in {"wilderness_hut", "alpine_hut"}:
            ax.plot(x, y, "s", color="#a0522d", ms=4.5, zorder=5)
            ax.annotate(
                tags.get("name", ""), (x, y), xytext=(4, -6), textcoords="offset pixels",
                fontsize=5.5, color="#6b3410", zorder=6,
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


VIEWS = (
    (1600, 20, "~3.2 km  (zoom out)"),
    (800, 22, "~1.6 km  (mid)"),
    (400, 24, "~0.8 km  (zoom in)"),
)


def render_views(
    osm_path: Path, center: Point, out: Path, scale: int = 2, dem: Path | None = None
) -> Path:
    """Write a side-by-side PNG of three zoom levels at the real 260 px size (scaled up)."""
    span = 0.02
    osm = load(osm_path, (center[0] - span, center[1] - span, center[0] + span, center[1] + span))
    panels = [_render(osm, center, half, res, dem) for half, res, _ in VIEWS]
    pad, head = 8, 22
    sheet = Image.new(
        "RGB", (len(panels) * (PX * scale + pad) + pad, PX * scale + head + pad), "white"
    )
    draw = ImageDraw.Draw(sheet)
    for i, (img, (_, _, label)) in enumerate(zip(panels, VIEWS, strict=True)):
        x = pad + i * (PX * scale + pad)
        sheet.paste(img.resize((PX * scale, PX * scale), Image.Resampling.NEAREST), (x, head))
        draw.text((x, 5), f"{label}  |  {PX}x{PX}px shown x{scale}", fill="black")
    sheet.save(out)
    return out
