"""Render watch-sized previews (260x260 px) of the converted OSM data.

This reproduces the *intent* of the style (same colours, pixel widths and zoom-visibility
thresholds as ``garmin/style.py`` and ``garmin/styles/swisstopo/*``). It is not Garmin's
renderer, so treat it as a close approximation.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from swisstopo_garmin.preview.osmdata import Point, load
from swisstopo_garmin.preview.render import PX, render_panel

__all__ = ["PX", "VIEWS", "render_views"]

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
    panels = [render_panel(osm, center, half, res, dem) for half, res, _ in VIEWS]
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
