"""Hill shading (for previews), the same idea Garmin devices apply to embedded DEM data."""

from __future__ import annotations

import numpy as np
import numpy.typing as npt

FloatArray = npt.NDArray[np.float64]


def hillshade(
    z: FloatArray, step: float, *, azimuth: float = 315.0, altitude: float = 45.0
) -> FloatArray:
    """Lambertian hillshade in [0, 1]; flat ground comes out at sin(altitude).

    ``azimuth`` is the sun direction in degrees clockwise from north (315 = north-west,
    the cartographic convention). ``z`` rows run north to south.
    """
    gy, gx = np.gradient(z, step)
    slope = np.arctan(np.hypot(gx, gy))
    aspect = np.arctan2(-gx, gy)  # direction the slope faces (rows increase southwards)
    az = np.radians(azimuth)  # both angles are clockwise from north
    alt = np.radians(altitude)
    shade = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect)
    out: FloatArray = np.clip(shade, 0.0, 1.0)
    return out
