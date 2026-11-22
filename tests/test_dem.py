import numpy as np

from swisstopo_garmin.dem.hgt import SIZE, VOID, tile_name, tiles_for, to_int16
from swisstopo_garmin.dem.shading import hillshade


def test_flat_ground_is_constant_and_sun_facing_slopes_are_brighter() -> None:
    flat = hillshade(np.zeros((20, 20)), 10.0)
    assert np.allclose(flat, np.sin(np.radians(45)))
    # A ramp rising towards the north-west faces away from the NW sun's light: darker,
    # while one falling towards the north-west faces the sun: brighter.
    yy, xx = np.mgrid[0:20, 0:20].astype(float)
    towards_sun = hillshade(10.0 * (yy + xx), 10.0)  # rises to the south-east, falls to the NW
    away = hillshade(-10.0 * (yy + xx), 10.0)
    assert towards_sun[10, 10] > flat[10, 10] > away[10, 10]


def test_hgt_naming_and_void_mapping() -> None:
    assert tile_name(46, 9) == "N46E009.hgt"
    assert tile_name(-3, -70) == "S03W070.hgt"
    z = np.array([[500.4, np.nan], [3.4e38, -9999.0]], dtype=np.float32)
    out = to_int16(z)
    assert out[0, 0] == 500 and out[0, 1] == VOID and out[1, 0] == VOID and out[1, 1] == VOID


def test_tiles_cover_switzerland() -> None:
    tiles = set(tiles_for((2_480_000.0, 1_070_000.0, 2_840_000.0, 1_300_000.0)))
    assert (46, 9) in tiles and (47, 8) in tiles and (45, 7) in tiles
    assert SIZE == 3601


def test_horn_slope_recovers_a_plane_and_bands() -> None:
    from swisstopo_garmin.dem.slopes import band_of, horn_slope

    rise = np.tan(np.radians(37.0)) * 10.0  # metres per 10 m pixel
    z = np.tile(np.arange(30) * rise, (30, 1))  # a plane rising to the east at 37 degrees
    s = horn_slope(z, 10.0)
    assert np.allclose(s[5:-5, 5:-5], 37.0, atol=0.01)
    assert [band_of(x) for x in (29.9, 30.0, 34.9, 35.0, 44.9, 45.0, 50.0)] == [
        0,
        30,
        30,
        35,
        40,
        45,
        50,
    ]
    assert band_of(79.0) == 50 and band_of(12.0) == 0
