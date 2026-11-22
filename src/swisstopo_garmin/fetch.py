"""Download the latest swissTLM3D GeoPackage from the swisstopo STAC API."""

from __future__ import annotations

import logging
import zipfile
from pathlib import Path

import httpx

log = logging.getLogger(__name__)

STAC_ITEMS = "https://data.geo.admin.ch/api/stac/v0.9/collections/ch.swisstopo.swisstlm3d/items"
USER_AGENT = "swisstopo-garmin/0.1"


def latest_gpkg_url(client: httpx.Client) -> str:
    items = client.get(STAC_ITEMS).raise_for_status().json()["features"]
    newest = max(items, key=lambda it: it["properties"]["datetime"])
    for name, asset in newest["assets"].items():
        if name.endswith(".gpkg.zip"):
            return str(asset["href"])
    msg = f"no GeoPackage asset in {newest['id']}"
    raise LookupError(msg)


DEM_URL = (
    "https://data.geo.admin.ch/ch.swisstopo.swissaltiregio/swissaltiregio/"
    "swissaltiregio_2056_5728.tif"
)


def _download(client: httpx.Client, url: str, dest: Path) -> None:
    """Resumable streaming download (single request, HTTP Range if partially present)."""
    have = dest.stat().st_size if dest.exists() else 0
    log.info("downloading %s (have %d bytes)", url, have)
    headers = {"Range": f"bytes={have}-"} if have else {}
    with client.stream("GET", url, headers=headers) as resp:
        if resp.status_code == 416:  # already complete
            return
        resp.raise_for_status()
        mode = "ab" if resp.status_code == 206 else "wb"
        with dest.open(mode) as fh:
            for chunk in resp.iter_bytes(1 << 20):
                fh.write(chunk)


def fetch_dem(out_dir: Path) -> Path:
    """Download the 10 m swissALTIRegio elevation model (one ~10 GB GeoTIFF)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / DEM_URL.rsplit("/", 1)[-1]
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=60, follow_redirects=True) as c:
        _download(c, DEM_URL, dest)
    return dest


WINTER_URLS = (
    "https://data.geo.admin.ch/ch.swisstopo-karto.skitouren/skitouren/skitouren_2056.gpkg.zip",
    "https://data.geo.admin.ch/ch.swisstopo-karto.schneeschuhrouten/schneeschuhrouten/"
    "schneeschuhrouten_2056.gpkg.zip",
)


def fetch_winter(out_dir: Path) -> Path:
    """Download the ski-tour and snowshoe route GeoPackages (~25 MB) and unzip them."""
    out_dir.mkdir(parents=True, exist_ok=True)
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=120, follow_redirects=True) as c:
        for url in WINTER_URLS:
            dest = out_dir / url.rsplit("/", 1)[-1]
            _download(c, url, dest)
            with zipfile.ZipFile(dest) as zf:
                zf.extractall(out_dir)
    return out_dir


def fetch(out_dir: Path) -> Path:
    """Download (resumable) and unzip the newest GeoPackage; return its path."""
    out_dir.mkdir(parents=True, exist_ok=True)
    with httpx.Client(
        headers={"User-Agent": USER_AGENT}, timeout=60, follow_redirects=True
    ) as client:
        url = latest_gpkg_url(client)
        zip_path = out_dir / url.rsplit("/", 1)[-1]
        _download(client, url, zip_path)
    with zipfile.ZipFile(zip_path) as zf:
        member = next(n for n in zf.namelist() if n.endswith(".gpkg"))
        target = out_dir / member
        if not target.exists():
            log.info("unzipping %s", member)
            zf.extract(member, out_dir)
    return target
