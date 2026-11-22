"""Tags for features derived from the elevation model (contours, slope bands)."""

from __future__ import annotations

from swisstopo_garmin.tags.common import Tags


def contour_tags(level: int) -> Tags:
    """Contour line at ``level`` metres: major every 500 m, medium every 100 m, else minor."""
    if level % 500 == 0:
        ext = "elevation_major"
    elif level % 100 == 0:
        ext = "elevation_medium"
    else:
        ext = "elevation_minor"
    return {"contour": "elevation", "contour_ext": ext, "ele": str(level)}


def slope_tags(band: int) -> Tags:
    """Slope band label (30, 35, 40, 45 or 50 degrees) -> the tag the mkgmap rules key on."""
    return {"swisstopo:slope": str(band)}
