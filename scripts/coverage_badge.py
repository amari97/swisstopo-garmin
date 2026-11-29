"""Write a flat coverage badge (SVG) from a Cobertura ``coverage.xml``.

Usage: python scripts/coverage_badge.py coverage.xml coverage.svg
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

# (minimum percent, colour), best first
COLOURS = [(90, "#4c1"), (75, "#a4a61d"), (60, "#dfb317"), (40, "#fe7d37"), (0, "#e05d44")]
LABEL = "coverage"
CHAR_W = 6.6  # average glyph width of Verdana 11 px, close enough for a badge


def percent(xml_path: Path) -> int:
    """Total coverage with branches, the figure ``pytest --cov`` prints as TOTAL."""
    root = ET.parse(xml_path).getroot()
    hit = int(root.attrib["lines-covered"]) + int(root.attrib["branches-covered"])
    total = int(root.attrib["lines-valid"]) + int(root.attrib["branches-valid"])
    return round(100 * hit / total)


def _text(x: float, y: int, content: str, shadow: str = "") -> str:
    return f'<text x="{x}" y="{y}"{shadow}>{content}</text>'


def badge(pct: int) -> str:
    colour = next(c for floor, c in COLOURS if pct >= floor)
    value = f"{pct}%"
    lw, vw = round(len(LABEL) * CHAR_W) + 10, round(len(value) * CHAR_W) + 10
    w = lw + vw
    shade = ' fill="#010101" fill-opacity=".3"'
    ns = "http://www.w3.org/2000/svg"
    fonts = "Verdana,Geneva,DejaVu Sans,sans-serif"
    return "\n".join(
        [
            f'<svg xmlns="{ns}" width="{w}" height="20" role="img" aria-label="{LABEL}: {value}">',
            f"<title>{LABEL}: {value}</title>",
            '<linearGradient id="s" x2="0" y2="100%">',
            '<stop offset="0" stop-color="#bbb" stop-opacity=".1"/>',
            '<stop offset="1" stop-opacity=".1"/></linearGradient>',
            f'<clipPath id="r"><rect width="{w}" height="20" rx="3" fill="#fff"/></clipPath>',
            '<g clip-path="url(#r)">',
            f'<rect width="{lw}" height="20" fill="#555"/>',
            f'<rect x="{lw}" width="{vw}" height="20" fill="{colour}"/>',
            f'<rect width="{w}" height="20" fill="url(#s)"/></g>',
            f'<g fill="#fff" text-anchor="middle" font-family="{fonts}" font-size="11">',
            _text(lw / 2, 15, LABEL, shade) + _text(lw / 2, 14, LABEL),
            _text(lw + vw / 2, 15, value, shade) + _text(lw + vw / 2, 14, value),
            "</g></svg>",
            "",
        ]
    )


def main() -> None:
    src, dst = (Path(a) for a in sys.argv[1:3])
    dst.write_text(badge(percent(src)), encoding="utf-8")


if __name__ == "__main__":
    main()
