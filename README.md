# swisstopo-garmin

[![CI](https://github.com/amari97/swisstopo-garmin/actions/workflows/ci.yml/badge.svg)](https://github.com/amari97/swisstopo-garmin/actions/workflows/ci.yml)
[![codecov](https://codecov.io/github/amari97/swisstopo-garmin/graph/badge.svg?token=UQDG1FYT2S)](https://codecov.io/github/amari97/swisstopo-garmin)

Build a routable Garmin vector map (`gmapsupp.img`) of Switzerland from swisstopo's open data,
styled for the small screen of a Garmin watch (target: fenix 7 / 8).

> **Unofficial project.** It is not affiliated with, endorsed by or supported by swisstopo, the
> Federal Office of Topography, or Garmin. swisstopo and Garmin are the property of their owners.
> The map data comes from swisstopo's free geodata; see [Licence](#licence).

![Town and mountain previews at three zoom levels](docs/img/davos.png)
![Glacier and ski-route previews at three zoom levels](docs/img/jungfrau.png)

*Previews of Davos (top) and the Jungfrau region (bottom), each at three zoom levels, drawn at
the fenix 7's 260 × 260 px with hill shading. They come from this project's preview renderer,
which approximates the Garmin style; they are not screenshots from a watch. Map data © swisstopo
(swissTLM3D, ski and snowshoe routes); contours, slope bands and shading are derived from
swissALTIRegio. Full credit in [`DATA_LICENSE.md`](DATA_LICENSE.md).*

## Contents of the map

| Source | Content |
|---|---|
| **swissTLM3D** | Roads and trails (coloured by hiking difficulty), water, land cover, rail, lifts, buildings (>= 50 m²), settlement names sized by population, summits, passes, huts and remote inns, stations |
| **swissALTIRegio** (10 m DEM) | Contour lines (20 m minor, 100 m medium, 500 m major, in metres), avalanche-style slope bands, optional hill shading |
| **Winter routes** | Ski-tour routes coloured by SAC grade, snowshoe routes |

A national build is about 550 MiB without hill shading and 610 MiB with it.

## Requirements

- Python 3.12 or later and [uv](https://docs.astral.sh/uv/)
- Java, [mkgmap](https://www.mkgmap.org.uk/) and mkgmap-splitter
- Disk space for about 15 GB of downloads and a 14 GB intermediate OSM file
- RAM: about 2 GB for `convert`; `build` gives Java 5.5 GB of heap by default (`--heap-mb`)

```bash
sudo apt-get install -y mkgmap mkgmap-splitter default-jre-headless
uv sync
```

## Usage

**1. Download the data.** Nothing queries swisstopo after this step.

```bash
uv run swisstopo-garmin fetch                # swissTLM3D, ~4.8 GB zip -> data/tlm
uv run swisstopo-garmin fetch --dem          # swissALTIRegio, one ~10 GB GeoTIFF -> data/dem
uv run swisstopo-garmin fetch --winter       # ski + snowshoe routes, ~25 MB -> data/winter
uv run swisstopo-garmin hgt                  # DEM -> .hgt tiles for hill shading -> data/hgt
```

**2. Convert to OSM XML** (about 25 minutes for the whole country).

```bash
uv run swisstopo-garmin convert data/tlm/*.gpkg -o data/build/ch.osm \
    --contours 20 --slope-classes --winter data/winter
```

`--bbox min_e,min_n,max_e,max_n` (LV95 metres) restricts the run to a test area and takes seconds.

**3. Build the Garmin map.**

```bash
uv run swisstopo-garmin build data/build/ch.osm -o data/out/swisstopo_ch_shaded.img \
    --dem-dir data/hgt                       # omit --dem-dir for a map without hill shading
```

**4. Install.** Copy the `.img` into the watch's `Garmin` folder under a name that does not
overwrite another map. Whether a fenix loads several `.img` files, and whether it draws the
embedded hill shading, has not been verified.

## Pipeline

```
swissTLM3D GeoPackage ─┐
winter routes ─────────┼─> OSM XML ─> mkgmap-splitter ─> mkgmap (style + TYP) ─> gmapsupp.img
DEM ───────────────────┘
```

Features are written as OSM XML with OSM-style tags, split into tiles, and compiled by mkgmap
with the style in `garmin/styles/swisstopo/`. Node ids are derived from coordinates so that
touching features share nodes, which routing needs; they are renumbered densely at the end
because the splitter cannot handle sparse ids.

## Style for small screens

`garmin/style.py` is the single source of truth for colours and pixel widths. It generates the
TYP file and drives the preview. The mkgmap rules in `garmin/styles/swisstopo/` map tags to
Garmin types, with resolution thresholds so that fine detail (minor contours, buildings) only
appears when zoomed in.

- **Hiking trails:** continuous 2 px lines; yellow for hiking, red for mountain hiking, blue for
  alpine. They use routable standard types (0x0d-0x0f), because extended types cannot be routed.
- **Slope bands:** swisstopo's five classes, 30-35, 35-40, 40-45, 45-50 and 50+ degrees. Garmin
  has no real transparency, so the bands are dot patterns: 70 % transparent for the mild
  classes, denser for the steep ones.
- **Ski routes:** solid blue, purple or magenta by SAC grade band, with a white edge.
- **Labels:** black, NormalFont (Garmin TYP has no bold). Settlement names use Garmin's city
  types, so larger places get larger labels and show at coarser zoom levels.
- **Dashed lines:** lifts, ferries, snowshoe routes and rail tunnels (thin grey). Huts get a hut
  icon and inns a restaurant icon.

### Preview

The preview renderer, which produced the images at the top, approximates the style at the
fenix 7's real 260 × 260 px, at three zoom levels. It is not Garmin's renderer: check the real
map on the watch or in BaseCamp / QMapShack.

```bash
uv sync --extra preview
uv run swisstopo-garmin preview data/build/davos.osm --lon 9.8355 --lat 46.8003 \
    --dem data/dem/swissaltiregio_2056_5728.tif -o preview.png
```

## Architecture

```
swisstopo_garmin/
  cli.py, commands/   thin CLI: one module per subcommand (NAME, HELP, add_arguments, run)
  convert.py          the pipeline: sources -> simplify + reproject -> OSM sink -> assemble
  features.py         the seam: a Source yields Batches (kind, LV95 geometries, OSM tags)
  geometry.py         LV95 -> WGS84, simplification
  layers/             Sources: GeoPackage layers (tlm.py, winter.py) and DEM layers (dem.py)
  tags/               pure attribute -> OSM tag mappings, one module per domain
  dem/                DEM blocks, contours, slope bands, .hgt tiles, hill shading
  osm/                id encoding, a disk-backed node set, the sink, final assembly
  garmin/             the look (style.py -> TYP), mkgmap rules (styles/), splitter/mkgmap runner
  preview/            watch-sized preview renderer (optional extra)
  fetch.py            downloads
```

Dependencies point one way: `commands -> convert -> layers -> tags/dem -> geometry`, with `osm`
and `garmin` as leaves. Nothing in `convert` knows what a road or a contour is.

### Adding a layer

For example, wildlife zones:

1. `tags/`: a pure function from a row's attributes to OSM tags (return `None` to drop the row).
2. `layers/`: a `LayerSpec` for a GeoPackage layer, or a new `Source` class if the data is
   derived. Register it in `layers/tlm.py` or `layers/winter.py`, or in `build_sources`.
3. `garmin/styles/swisstopo/{lines,polygons,points}`: a rule from the tag to a Garmin type.
4. `garmin/style.py`: the colour and width for that type. A test checks that the rules and the
   style stay in sync.

## Accuracy and limitations

- **Slope bands are derived, not official.** They use Horn's method on the 10 m DEM. Compared
  pixel by pixel with swisstopo's slope layer in four regions, the steep zones overlap with an
  IoU of 0.84-0.94 and the total steep area agrees within a few percent. Use them for
  orientation, never instead of swisstopo's layer or the avalanche bulletin.
- **Hut icons are a heuristic.** They come from names ("Hütte", "Cabane", "Capanna" and so on)
  and use classes. swissTLM3D has no hut details such as beds, staffing or opening times.
- **Device behaviour is unverified.** Font settings, hill shading and loading several maps at
  once depend on the watch firmware.

## Licence

The code is released under the MIT licence (see [`LICENSE`](LICENSE)).

Maps built with it contain swisstopo data, which may be used, processed, shared and used
commercially, provided the source is credited. The credit is needed when a map is passed on, not
for a map you keep for your own use. The credit text per dataset, including the longer
swissALTIRegio one, is in [`DATA_LICENSE.md`](DATA_LICENSE.md).

## Development

```bash
uv sync                        # the dev group includes the preview dependencies, which mypy needs
uv run ruff check . && uv run ruff format --check . && uv run mypy
uv run pytest --cov            # coverage report in the terminal
```

GitHub Actions runs the same checks on every push and pull request (`.github/workflows/ci.yml`).
