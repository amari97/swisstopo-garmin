"""Hill-shading underlay for the preview, from the local DEM."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import rasterio
from matplotlib.axes import Axes
from pyproj import Transformer
from rasterio.windows import from_bounds

from swisstopo_garmin.dem.shading import hillshade
from swisstopo_garmin.preview.osmdata import Point

_TO_LV95 = Transformer.from_crs(4326, 2056, always_xy=True)


def draw_hillshade(ax: Axes, dem: Path, center: Point, half_m: float) -> None:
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
