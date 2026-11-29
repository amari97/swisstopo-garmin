# From swisstopo data to map features

How a swissTLM3D row becomes something on the watch, and at which zoom level it appears. Use this
page to find where to change a rule. The code is the source of truth: if a table here disagrees
with it, the code wins.

```
swissTLM3D attribute ──> OSM tags ──────────> Garmin type ──────> colour, width, icon
        tags/*.py          garmin/styles/swisstopo/    garmin/style.py (TYP file)
```

1. **`layers/`** picks the GeoPackage layers and rows to read (`layers/tlm.py`, `layers/winter.py`,
   `layers/dem.py`).
2. **`tags/`** turns a row's attributes into OSM tags, or `None` to drop the row.
3. **`garmin/styles/swisstopo/`** (mkgmap rules) maps tags to a Garmin type and sets the zoom level
   at which it shows.
4. **`garmin/style.py`** gives each type a colour, width, dash pattern or icon, and writes the TYP
   file. The preview renderer reads the same definitions.

## Zoom levels

`options` defines four levels, written `level:resolution`: `0:24, 1:22, 2:20, 3:18`. A rule with
`resolution N` shows the feature on every level whose resolution is at least `N`. In practice the
rules fall into four groups:

| Rule resolution | Shown at | Typical content |
|---|---|---|
| 18 | all four levels | motorways, trunk and primary roads, lakes, glaciers, cities |
| 19-20 | the three most detailed levels | secondary and tertiary roads, hiking trails, forest, rock, scree, slope bands, lifts, ski routes, major contours |
| 21-22 | the two most detailed levels | tracks, minor roads, streams, villages, summits, passes, huts, medium contours |
| 23-24 | the most detailed level only | service roads, minor contours, buildings, restaurants, viewpoints, springs |

## Roads and trails

Source: `tlm_strassen_strasse`, mapped by `tags/roads.py`. Ferries come from the same layer. The
rules are in `lines`.

| swissTLM3D `objektart` | OSM tag | Garmin type | Zoom rule |
|---|---|---|---|
| Autobahn | `highway=motorway` | 0x01 | 18 |
| Autostrasse | `highway=trunk` | 0x02 | 18 |
| 10 m, 8 m, 6 m or 4 m road with `verkehrsbedeutung` Durchgangsstrasse | `primary` | 0x03 | 18 |
| same widths with Verbindungsstrasse | `secondary` | 0x04 | 19 |
| 10 m, 8 m road | `tertiary` | 0x05 | 20 |
| 6 m road | `unclassified` | 0x06 | 21 |
| 4 m road | `residential` | 0x06 | 22 |
| 3 m road, Verbindung, Zufahrt, Platz | `service` | 0x07 | 23 |
| 2 m Weg | `track` | 0x0a | 21 |
| 1 m Weg, Markierte Spur, Klettersteig | `path` | 0x16 | 22 |
| Faehre | `route=ferry` | 0x1a | 20 |

Traffic significance beats width, so a through road gets the main-road style whatever its width.
Stairs, bridges, tunnels and fords come from `kunstbaute`.

**Hiking trails.** A path, steps or track with a `wanderwege` classification gets an `sac_scale`:
Wanderweg is `hiking`, Bergwanderweg `mountain_hiking`, Alpinwanderweg `demanding_alpine_hiking`.
These use the routable types 0x0d, 0x0e and 0x0f, drawn as continuous 2 px lines in yellow, red and
blue, from zoom rule 20. They replace the plain path style, which is why marked trails stand out
from unmarked ones.

**Access.** Paths and steps are closed to cars, trucks, buses and bicycles in the routing rules, so
routing on the watch treats them as pedestrian-only. Private roads (`access=private`) are closed to
motor traffic.

## Water, land cover and buildings

| Source layer | OSM tag | Garmin type | Zoom rule |
|---|---|---|---|
| `tlm_bb_bodenbedeckung` Stehende Gewaesser, Fliessgewaesser | `natural=water` | 0x3c, or 0x41 under 100 000 m² | 18 / 22 |
| Gletscher, Schneefeld Toteis | `natural=glacier` | 0x4d | 18 |
| Feuchtgebiet | `natural=wetland` | 0x51 | 21 |
| Wald, Wald offen | `landuse=forest` | 0x50 | 20 |
| Gebueschwald, Gehoelzflaeche | `natural=scrub` | 0x4f | 21 |
| Fels, Felsbloecke | `natural=bare_rock` | 0x52 | 20 |
| Fels locker, Lockergestein and similar | `natural=scree` | 0x53 | 20 |
| `tlm_gewaesser_fliessgewaesser` (surface only) | `waterway=stream`, `canal` | 0x18 | 22 |
| `tlm_bauten_gebaeude_footprint` (50 m² or more) | `building=yes` | 0x13 | 24 |

Land-cover polygons under 2 500 m² and buildings under 50 m² are dropped when converting, to
save space. Underground streams (about a quarter of the segments) are dropped too.

## Rail and lifts

| Source layer | OSM tag | Garmin type | Zoom rule |
|---|---|---|---|
| `tlm_oev_eisenbahn` | `railway=rail`, `narrow_gauge`, `funicular` | 0x14 | 19 |
| same, in a tunnel | same, `tunnel=yes` | 0x10c06 (thin grey, dashed) | 22 |
| same, tram and metro | `railway=tram`, `subway` | 0x14 | 22 |
| `tlm_oev_uebrige_bahn` (in service) | `aerialway=*` | 0x10c01 (dashed) | 20 |

Lines out of service are dropped. Lifts use an extended type (0x10c01), which cannot be routed.

## Names and points

| Source | OSM tag | Garmin type | Zoom rule |
|---|---|---|---|
| Settlements by population: over 50 000 | `place=city` | 0x0400 | 18 |
| 10 000 to 49 999 | `place=town`, `swisstopo:size=large` | 0x0600 | 18 |
| 2 000 to 9 999 | `place=town` | 0x0800 | 20 |
| 100 to 1 999 | `place=village` | 0x0b00 | 21 |
| 20 to 99 | `place=hamlet` | 0x0d00 | 22 |
| under 20 (alps and similar) | `place=locality` | 0x1100 | 23 |
| Summits (Gipfel, Huegel, Felskopf) with a name | `natural=peak`, name and `ele` | 0x6616 | 22 |
| Pass, Strassenpass | `mountain_pass=yes` | 0x6614 | 22 |
| Huts | `tourism=wilderness_hut` or `alpine_hut` | 0x2b07 / 0x2b02 | 22 |
| Remote inns | `amenity=restaurant` | 0x2a00 | 23 |
| Lookout towers | `tourism=viewpoint` | 0x2c04 | 23 |
| Wasserfall, Quelle, Grotte, Brunnen | `waterfall`, `spring`, `cave_entrance`, `drinking_water` | various | 23-24 |
| Train stations, ferry stops | `railway=station`, `amenity=ferry_terminal` | 0x2f08 | 21 |

Only the first form of a multilingual name is kept (`Biel/Bienne | Bienna` becomes
`Biel/Bienne`). Districts inside towns, bus stops and lift stations are left out as clutter.

**Huts are a heuristic.** swissTLM3D has no hut category. `tags/buildings.py` classifies a building
by its use (Schutzhuette, a remote Gasthof) or by words in its name (Hütte, Cabane, Capanna,
Rifugio and others), and gives club names (SAC, CAS, CAI and so on) to unclassified huts. Expect
some wrong ones.

## Derived from the elevation model

Source: swissALTIRegio, through `dem/` and `layers/dem.py`. No swisstopo vector layer is involved.

| Feature | OSM tag | Garmin type | Zoom rule |
|---|---|---|---|
| Contours, every 500 m | `contour_ext=elevation_major`, labelled in metres | 0x22 | 20 |
| Contours, every 100 m | `elevation_medium`, labelled | 0x21 | 22 |
| Other contours (the `--contours` interval) | `elevation_minor` | 0x20 | 23 |
| Slope 30-35, 35-40, 40-45 degrees | `swisstopo:slope=30`, `35`, `40` | 0x10c10, 0x10c11, 0x10c12 | 20 |
| Slope 45-50 degrees | `swisstopo:slope=45` | 0x10c13 | 20 |
| Slope over 50 degrees | `swisstopo:slope=50` | 0x54 | 20 |
| Hill shading | not a feature: `.hgt` tiles embedded by mkgmap (`build --dem-dir`) | | |

Slope bands are computed with Horn's method on the 10 m DEM. They are not swisstopo's own slope
layer; see the README's accuracy section for how closely they agree.

## Winter routes

Source: swisstopo's ski-tour and snowshoe route GeoPackages, `tags/winter.py`.

| Feature | OSM tag | Garmin type | Zoom rule |
|---|---|---|---|
| Ski tour, SAC grade L to WS+ (1-5) or unknown | `swisstopo:skitour=easy` / `unknown` | 0x10c02 | 20 |
| Ski tour, ZS (6-8) | `swisstopo:skitour=moderate` | 0x10c03 | 20 |
| Ski tour, S- and harder (9 and up) | `swisstopo:skitour=hard` | 0x10c04 | 20 |
| Snowshoe route | `swisstopo:snowshoe=yes` | 0x10c05 | 21 |

The colour of each type, its width and its dash pattern are in `garmin/style.py`, not in the rules.

## Checking a change

`tests/test_style.py` checks that every line and polygon type in the rules has a style, and the
preview tests check zoom gating. The quick way to see the effect of a rule or colour change is
`swisstopo-garmin preview` on a small `--bbox` extract; see [`cli.md`](cli.md).
