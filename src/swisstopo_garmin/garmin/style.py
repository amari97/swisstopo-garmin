"""Single source of truth for the map's look.

Each entry maps a Garmin type code to colours and widths. It drives both the
TYP file written for the watch and the preview renderer, so they cannot drift
apart. Which OSM tags use which type lives in ``style/swisstopo/*`` (mkgmap rules).

Design goals for a small screen: few classes, strong contrast, 1-2 px lines,
fine detail (minor contours, buildings) only at the most zoomed-in levels.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

SLOPE_COVERAGE = 30  # percent painted for the mild bands = 70% transparent
_BAYER4 = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))
BACKGROUND = "#faf8e6"  # swisstopo's warm cream
# Labels (contour heights, road and river names): black for contrast. Garmin TYP has no bold;
# the only weights are Small/Normal/LargeFont, so "thicker" means NormalFont.
LABEL_COLOR = "#000000"
LABEL_FONT = "NormalFont"


@dataclass(frozen=True, slots=True)
class PolygonStyle:
    name: str
    type: int
    fill: str | None  # None = transparent (hatch only)
    hatch: str | None = None  # diagonal hatch colour drawn over what is underneath
    stipple: str | None = None  # dotted fill of this colour: a see-through tint
    coverage: int = 50  # % of pixels the stipple paints (the rest stays transparent)


@dataclass(frozen=True, slots=True)
class LineStyle:
    name: str
    type: int
    color: str
    width: int = 1
    border: str | None = None  # border colour; border adds 1 px each side
    dash: tuple[int, int] | None = None  # (on, off) pixels


POLYGONS: tuple[PolygonStyle, ...] = (
    PolygonStyle("forest", 0x50, "#bfdcae"),
    PolygonStyle("scrub", 0x4F, "#d6e8bd"),
    PolygonStyle("rock", 0x52, "#cdc6bf"),
    PolygonStyle("scree", 0x53, "#ebe7e1"),
    PolygonStyle("glacier", 0x4D, "#cfe6f6"),
    PolygonStyle("water", 0x3C, "#8fc3e8"),
    PolygonStyle("water_small", 0x41, "#8fc3e8"),
    PolygonStyle("wetland", 0x51, "#cfe3da"),
    # Avalanche-terrain slope bands in swisstopo's own colours. Garmin has no real alpha, so each
    # band paints a share of its pixels (an ordered dither) and the terrain shows through the
    # rest. The mild bands are 70% transparent; the two steepest get denser so they stand out.
    PolygonStyle("slope_30", 0x10C10, None, stipple="#f2e50a", coverage=SLOPE_COVERAGE),
    PolygonStyle("slope_35", 0x10C11, None, stipple="#f46f24", coverage=SLOPE_COVERAGE),
    PolygonStyle("slope_40", 0x10C12, None, stipple="#de055b", coverage=50),
    PolygonStyle("slope_45", 0x10C13, None, stipple="#c889bb", coverage=75),
    # 50 deg and up (swisstopo draws it dark grey): hatched, so it doubles as the rock-face
    # / cliff marker and stays readable over the grey rock polygons
    PolygonStyle("slope_50", 0x54, None, hatch="#4b4b4b"),
    PolygonStyle("building", 0x13, "#2b2926"),
)

LINES: tuple[LineStyle, ...] = (
    LineStyle("motorway", 0x01, "#ffb000", 3, "#6b4a00"),
    LineStyle("trunk", 0x02, "#ffb000", 3, "#6b4a00"),
    LineStyle("primary", 0x03, "#ffd84d", 3, "#4a3a00"),
    LineStyle("secondary", 0x04, "#fff0a8", 3, "#6b5a2a"),
    LineStyle("tertiary", 0x05, "#ffffff", 3, "#6b6258"),
    LineStyle("minor_road", 0x06, "#ffffff", 2, "#6b6258"),
    LineStyle("service", 0x07, "#ffffff", 1, "#8a8278"),
    LineStyle("ramp", 0x09, "#ffb000", 2, "#6b4a00"),
    LineStyle("track", 0x0A, "#4d4d4d", 2),
    LineStyle("rail", 0x14, "#222222", 2),
    LineStyle("rail_tunnel", 0x10C06, "#808080", 1, dash=(4, 3)),  # not routed: own type
    LineStyle("ferry", 0x1A, "#3b7bc4", 2, dash=(8, 8)),
    LineStyle("path", 0x16, "#6b5a48", 1),
    LineStyle("stream", 0x18, "#4f9ad6", 1),
    LineStyle("contour_minor", 0x20, "#c19e7c", 1),
    LineStyle("contour_medium", 0x21, "#9b6b45", 1),
    LineStyle("contour_major", 0x22, "#6e4630", 1),
    # Trail classes use routable standard types (extended types cannot be routed).
    LineStyle("trail_hiking", 0x0D, "#e3a900", 2),
    LineStyle("trail_mountain", 0x0E, "#d40000", 2),
    LineStyle("trail_alpine", 0x0F, "#0033cc", 2),
    LineStyle("aerialway", 0x10C01, "#111111", 1, dash=(10, 4)),  # not red: clashes with trails
    # Winter routes (non-routable extended types). Harder grades sort later, so they draw on top.
    LineStyle("ski_easy", 0x10C02, "#0a2dff", 2, border="#ffffff"),
    LineStyle("ski_moderate", 0x10C03, "#8e24aa", 2, border="#ffffff"),
    LineStyle("ski_hard", 0x10C04, "#d5006d", 2, border="#ffffff"),
    LineStyle("snowshoe", 0x10C05, "#00a08a", 2, dash=(4, 4)),
)


def _xpm_solid(color: str) -> str:
    return f'Xpm="0 0 1 0"\n"1 c {color}"\n'


def _polygon_body(p: PolygonStyle) -> str:
    if p.stipple is not None:

        def painted(r: int, c: int) -> bool:
            return _BAYER4[r % 4][c % 4] < p.coverage * 16 / 100  # ordered dither

        rows = ["".join("1" if painted(r, c) else "2" for c in range(32)) for r in range(32)]
        body = f'Xpm="32 32 2 1"\n"1 c {p.stipple}"\n"2 c none"\n'
        return body + "".join(f'"{row}"\n' for row in rows)
    if p.hatch is None:
        assert p.fill is not None
        return _xpm_solid(p.fill)
    # Garmin polygon bitmaps are 32x32; draw 45-degree lines every 4 px, rest transparent
    rows = ["".join("1" if (r + c) % 4 == 0 else "2" for c in range(32)) for r in range(32)]
    body = f'Xpm="32 32 2 1"\n"1 c {p.hatch}"\n"2 c none"\n'
    return body + "".join(f'"{row}"\n' for row in rows)


def _label() -> str:
    return f"FontStyle={LABEL_FONT}\nCustomColor=Day\nDaycustomColor:{LABEL_COLOR}\n"


def _line_block(s: LineStyle) -> str:
    out = [f"[_line]\nType=0x{s.type:x}\nUseOrientation=N\n"]
    if s.dash:
        on, off = s.dash
        # Garmin line bitmaps are always 32 px wide: tile the pattern across it.
        row = (("1" * on + "2" * off) * (32 // (on + off) + 1))[:32]
        height = max(s.width, 1)
        out.append(f'Xpm="32 {height} 2 1"\n"1 c {s.color}"\n"2 c none"\n')
        out.append("".join(f'"{row}"\n' for _ in range(height)))
    else:
        out.append(f"LineWidth={s.width + (2 if s.border else 0)}\n")
        if s.border:
            out.append("BorderWidth=1\n")
            out.append(f'Xpm="0 0 2 0"\n"1 c {s.color}"\n"2 c {s.border}"\n')
        else:
            out.append(_xpm_solid(s.color))
    out.append(_label())
    out.append("[end]\n")
    return "".join(out)


def typ_text(*, family_id: int = 9001, product_id: int = 1) -> str:
    """Text-format TYP source (compiled by mkgmap)."""
    parts = [f"[_id]\nProductCode={product_id}\nFID={family_id}\nCodePage=1252\n[end]\n"]
    for p in POLYGONS:
        parts.append(f"[_polygon]\nType=0x{p.type:x}\n{_polygon_body(p)}{_label()}[end]\n")
    parts.extend(_line_block(s) for s in LINES)
    return "\n".join(parts)


def write_typ(path: Path, *, family_id: int = 9001, product_id: int = 1) -> Path:
    path.write_text(typ_text(family_id=family_id, product_id=product_id), encoding="cp1252")
    return path
