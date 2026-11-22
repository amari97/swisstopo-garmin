"""Matplotlib patches for the style's polygon looks (fill, dotted tint, hatch)."""

from __future__ import annotations

from matplotlib.patches import PathPatch
from matplotlib.path import Path as MplPath

from swisstopo_garmin.garmin.style import PolygonStyle
from swisstopo_garmin.preview.osmdata import Point


def _signed_area(ring: list[Point]) -> float:
    return 0.5 * sum(
        x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1], strict=False)
    )


def polygon_patch(ring: list[Point], holes: list[list[Point]], style: PolygonStyle) -> PathPatch:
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
