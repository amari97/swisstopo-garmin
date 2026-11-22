# swisstopo-garmin

Build a routable Garmin vector map (`gmapsupp.img`) of Switzerland from swisstopo's open data,
styled for the small screen of a Garmin watch (target: fenix 7/8).

What goes into the map:

- **swissTLM3D**: roads and trails (coloured by hiking difficulty), water, land cover, rail,
  lifts, buildings (>= 50 m2), settlement names (sized by population), summits, passes, huts
  and remote inns, stations.
- **swissALTIRegio** (10 m DEM): contour lines (20 m minor / 100 m medium / 500 m major, in
  metres), avalanche-style **slope bands**, and optional **hill shading**.
- **Winter**: ski-tour routes coloured by SAC grade, and snowshoe routes.

## Build

```bash
sudo apt-get install -y mkgmap mkgmap-splitter default-jre-headless
uv sync

uv run swisstopo-garmin fetch                # swissTLM3D, ~4.8 GB zip -> data/tlm
uv run swisstopo-garmin fetch --dem          # swissALTIRegio, one ~10 GB GeoTIFF -> data/dem
uv run swisstopo-garmin fetch --winter       # ski + snowshoe routes, ~25 MB -> data/winter
uv run swisstopo-garmin hgt                  # DEM -> .hgt tiles for hill shading -> data/hgt

uv run swisstopo-garmin convert data/tlm/*.gpkg -o data/build/ch.osm \
    --contours 20 --slope-classes --winter data/winter       # ~25 min, ~2 GB RAM
uv run swisstopo-garmin build data/build/ch.osm -o data/out/swisstopo_ch_shaded.img \
    --dem-dir data/hgt                       # with hill shading (omit --dem-dir for none)
```

`convert --bbox min_e,min_n,max_e,max_n` (LV95 metres) builds a small test area in seconds.
All data after the downloads is local: nothing queries swisstopo while converting.

Copy the `.img` into the watch's `Garmin` folder, under a name that does not overwrite another
map. Whether a fenix loads several `.img` files, and whether it draws the embedded hill
shading, is not verified here.

Pipeline: data sources -> OSM XML with OSM-style tags -> mkgmap-splitter -> mkgmap with the
style in `garmin/styles/swisstopo/`. Node ids are derived from coordinates so that touching
features share nodes (needed for routing), then renumbered densely at the end (the splitter
cannot handle sparse ids). See *Architecture* below.

## Style (small screens)

`garmin/style.py` is the single source of truth for colours and pixel widths: it generates the
TYP file and drives `preview`. The mkgmap rules in `garmin/styles/swisstopo/` map tags to Garmin types, with
"resolution" thresholds so fine detail (minor contours, buildings) only shows when zoomed in.

- Hiking trails: continuous 2 px lines, yellow = hiking, red = mountain hiking, blue = alpine.
  They use routable standard types (0x0d-0x0f); extended types cannot be routed.
- Slope bands, swisstopo's five classes: 30-35, 35-40, 40-45, 45-50 and 50+ degrees (hatched).
  Garmin has no real transparency, so bands are dot patterns: 70% transparent for the mild
  ones, denser for the steep ones.
- Ski routes: solid blue / purple / magenta by SAC grade band, with a white edge.
- Labels are black, in NormalFont (Garmin TYP has no bold). Town names use Garmin's city
  types, so larger places get larger labels and appear when zoomed further out.
- Lifts, ferries, snowshoe routes and rail tunnels (thin grey) are dashed; huts get a hut icon, inns a restaurant icon.

```bash
uv sync --extra preview
uv run swisstopo-garmin preview data/build/davos.osm --lon 9.846 --lat 46.772 \
    --dem data/dem/swissaltiregio_2056_5728.tif -o preview.png
```

The preview renders at the fenix 7's real 260x260 px at three zoom levels. It approximates the
style; it is not Garmin's renderer, so check the real map on the watch or in BaseCamp/QMapShack.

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

**Adding a layer** (say, wildlife zones):

1. `tags/`: a pure function from a row's attributes to OSM tags (return `None` to drop it).
2. `layers/`: a `LayerSpec` for a GeoPackage layer, or a new `Source` class if the data is
   derived. Register it in `layers/tlm.py` / `layers/winter.py`, or in `build_sources`.
3. `garmin/styles/swisstopo/{lines,polygons,points}`: a rule from the tag to a Garmin type.
4. `garmin/style.py`: the colour and width for that type (a test checks both stay in sync).

## Accuracy notes

- **Slope bands are derived, not official.** They use Horn's method on the 10 m DEM. Checked
  pixel by pixel against swisstopo's slope layer in four regions, the steep zones overlap with
  IoU 0.84-0.94 and the total steep area matches within a few percent. Use them for orientation,
  never instead of swisstopo's layer or the avalanche bulletin.
- Hut icons come from names ("Hütte", "Cabane", "Capanna"...) and use classes; it is a
  heuristic, and swissTLM3D has no hut details (beds, staffing, opening times).

## Data sources and attribution

Intended for personal use. All datasets may be used, processed and shared provided the source
is credited ("A reference to the source is mandatory", swisstopo terms of use).

- **swissTLM3D** and the **ski / snowshoe routes**: (c) swisstopo, Federal Office of Topography.
- **swissALTIRegio** (contours, slope bands, shading): Bundesamt fuer Landestopografie swisstopo;
  because the model also covers border regions, the full credit swisstopo asks for names
  TINITALY (Tarquini et al. 2023, INGV, doi:10.13127/tinitaly/1.1), DGM Oesterreich
  (geoland.at), Bayerische Vermessungsverwaltung (DGM1), LGL Baden-Wuerttemberg (DGM1,
  dl-de/by-2-0) and IGN RGEAlti. Check swisstopo's current wording before redistributing a map
  built from it.

## Development

```bash
uv run ruff check . && uv run mypy && uv run pytest
```
