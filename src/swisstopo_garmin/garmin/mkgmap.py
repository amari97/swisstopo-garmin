"""Split the OSM file into tiles and compile a routable Garmin ``gmapsupp.img``."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from swisstopo_garmin.garmin.style import write_typ

MKGMAP_JAR = Path(os.environ.get("MKGMAP_JAR", "/usr/share/mkgmap/mkgmap.jar"))
STYLE_DIR = Path(__file__).parent / "styles"
SPLITTER_JAR = Path(os.environ.get("SPLITTER_JAR", "/usr/share/mkgmap-splitter/splitter.jar"))


def _java(jar: Path, args: list[str], heap_mb: int, log: Path) -> None:
    if not jar.exists():
        msg = f"{jar} not found (install mkgmap/mkgmap-splitter or set MKGMAP_JAR/SPLITTER_JAR)"
        raise FileNotFoundError(msg)
    cmd = ["java", f"-Xmx{heap_mb}m", "-jar", str(jar), *args]
    with log.open("w") as fh:
        subprocess.run(cmd, check=True, stdout=fh, stderr=subprocess.STDOUT)


# One DEM resolution per level of ``levels = 0:24, 1:22, 2:20, 3:18`` (mkgmap's documented set
# for 1 arc-second input); coarser at the zoomed-out levels to keep the map small.
DEM_DISTS = "3312,13248,26512,53024"


def _dem_args(dem_dir: Path | None) -> list[str]:
    if dem_dir is None:
        return []
    return [f"--dem={dem_dir}", f"--dem-dists={DEM_DISTS}"]


def split(osm: Path, out_dir: Path, *, heap_mb: int = 5500, max_nodes: int = 1_200_000) -> Path:
    """Split ``osm`` into tiles; return the mkgmap ``template.args`` file."""
    shutil.rmtree(out_dir, ignore_errors=True)
    out_dir.mkdir(parents=True)
    args = [f"--output-dir={out_dir}", f"--max-nodes={max_nodes}", "--mapid=63240001", str(osm)]
    _java(SPLITTER_JAR, args, heap_mb, out_dir.parent / "split.log")
    return out_dir / "template.args"


def compile_map(
    template: Path,
    out_dir: Path,
    *,
    family_id: int = 9001,
    name: str = "swisstopo TLM",
    heap_mb: int = 5500,
    dem_dir: Path | None = None,
    copyright_message: str | None = None,
) -> Path:
    """Run mkgmap over the tiles; return the resulting ``gmapsupp.img``.

    ``copyright_message`` is stored in the map and shown on the device; leave it unset for a
    map you keep for yourself.
    """
    shutil.rmtree(out_dir, ignore_errors=True)
    out_dir.mkdir(parents=True)
    args = [
        f"--output-dir={out_dir}",
        "--route",
        "--gmapsupp",
        f"--family-id={family_id}",
        "--product-id=1",
        f"--family-name={name}",
        f"--series-name={name}",
        f"--description={name} Switzerland",
        "--latin1",
        "--remove-short-arcs",
        "--drive-on=right",
        f"--style-file={STYLE_DIR}",
        "--style=swisstopo",
        *([f"--copyright-message={copyright_message}"] if copyright_message else []),
        *_dem_args(dem_dir),
        "-c",
        str(template),
        str(write_typ(out_dir.parent / "swisstopo.typ.txt", family_id=family_id)),
    ]
    _java(MKGMAP_JAR, args, heap_mb, out_dir.parent / "mkgmap.log")
    return out_dir / "gmapsupp.img"
