import re
import shutil
import subprocess
from pathlib import Path

import pytest

from swisstopo_garmin.garmin import style
from swisstopo_garmin.garmin.mkgmap import MKGMAP_JAR, STYLE_DIR
from swisstopo_garmin.tags import contour_tags as tags_for

_RULES = STYLE_DIR / "swisstopo"
_TYPE = re.compile(r"\[(0x[0-9a-f]+)")


def _types(name: str) -> set[int]:
    return {int(m, 16) for m in _TYPE.findall((_RULES / name).read_text())}


def test_every_line_and_polygon_type_has_a_look() -> None:
    # Extended-type lines (>= 0x10000) and standard ones alike must be styled in the TYP.
    assert _types("lines") <= {s.type for s in style.LINES}
    assert _types("polygons") <= {s.type for s in style.POLYGONS}


def test_trail_classes_use_routable_types() -> None:
    # mkgmap can only route standard types (<= 0x13); extended types would hide trails from routing
    trail_types = {s.type for s in style.LINES if s.name.startswith("trail_")}
    assert all(t <= 0x13 for t in trail_types)


def test_typ_text_defines_each_type_once() -> None:
    txt = style.typ_text()
    types = re.findall(r"Type=(0x[0-9a-f]+)", txt)
    assert len(types) == len(set(types)) == len(style.LINES) + len(style.POLYGONS)
    # Garmin line bitmaps must be exactly 32 px wide
    assert all(w == "32" for w in re.findall(r'Xpm="(\d+) \d+ 2 1"', txt))


def test_contour_tags() -> None:
    assert tags_for(1500)["contour_ext"] == "elevation_major"
    assert tags_for(1600)["contour_ext"] == "elevation_medium"
    assert tags_for(1620) == {
        "contour": "elevation",
        "contour_ext": "elevation_minor",
        "ele": "1620",
    }


@pytest.mark.skipif(
    not (shutil.which("java") and MKGMAP_JAR.exists()), reason="mkgmap not installed"
)
def test_typ_compiles_with_mkgmap(tmp_path: Path) -> None:
    typ = style.write_typ(tmp_path / "s.typ.txt")
    out = tmp_path / "out"
    out.mkdir()
    r = subprocess.run(
        ["java", "-jar", str(MKGMAP_JAR), f"--output-dir={out}", str(typ)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert "MapFailedExceptions: 0" in r.stdout + r.stderr
    assert (out / "s.typ.typ").exists() or any(p.suffix == ".typ" for p in out.iterdir())


def test_stipple_coverage_matches_each_slope_band() -> None:
    txt = style.typ_text()
    for p in (q for q in style.POLYGONS if q.stipple):
        m = re.search(
            rf'Type=0x{p.type:x}\n.*?Xpm="32 32 2 1"\n"1 c [^"]+"\n"2 c none"\n(.*?)\[end\]',
            txt,
            re.S,
        )
        assert m is not None, p.name
        rows = re.findall(r'"([12]{32})"', m.group(1))
        assert len(rows) == 32
        painted = sum(r.count("1") for r in rows) / (32 * 32)
        assert abs(painted - p.coverage / 100) < 0.03, p.name
    coverage = {q.name: q.coverage for q in style.POLYGONS if q.stipple}
    # steeper bands are never fainter than milder ones
    assert (
        coverage["slope_30"] <= coverage["slope_35"] <= coverage["slope_40"] <= coverage["slope_45"]
    )
