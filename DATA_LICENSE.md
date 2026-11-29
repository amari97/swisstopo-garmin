# Data licensing and attribution

The **code** in this repository is MIT-licensed (see `LICENSE`). It contains no swisstopo data.
The **maps it builds** (`.img`, `.osm`, preview images) are derived from the datasets below and
carry their terms, not the MIT licence.

Checked 2026-11-29 against swisstopo's terms of use for free geodata
(https://www.swisstopo.admin.ch/en/terms-of-use-free-geodata-and-geoservices) and the
swissALTIRegio product page. Terms can change: re-check before redistributing a map.

## What the terms allow

For swisstopo's free geodata, including all datasets used here, the data "may be used,
distributed and made accessible", and may be "enriched and processed and also used
commercially". One condition: **"A reference to the source is mandatory"**, in digital and
analogue publications and in any dissemination. So you may share or sell a map built with this
tool, as long as the credit below goes with it. The general FSDI terms (geo.admin.ch/terms-of-use)
also apply, and swisstopo may limit excessive use of its download services.

## Datasets and the credit each needs

| Dataset | Used for | Credit |
|---|---|---|
| swissTLM3D | roads, trails, water, land cover, rail, lifts, buildings, names | `© swisstopo` / `Federal Office of Topography swisstopo` |
| Ski-tour routes, snowshoe routes (swisstopo-karto) | winter routes | `© swisstopo` |
| swissALTIRegio | contours, slope bands, hill shading | the longer credit below |

Accepted forms of the swisstopo credit: "Federal Office of Topography swisstopo", "©swisstopo",
or the German / French / Italian name ("Bundesamt für Landestopografie swisstopo", ...).

### swissALTIRegio (2025 and later editions)

swissALTIRegio has its own source reference, because it includes foreign terrain data near the
border. Use this text:

> Bundesamt für Landestopografie swisstopo; Tarquini S., I. Isola, M. Favalli, A. Battistini,
> G. Dotta (2023). TINITALY, a digital elevation model of Italy with a 10 meters cell size
> (Version 1.1). Istituto Nazionale di Geofisica e Vulcanologia (INGV).
> https://doi.org/10.13127/tinitaly/1.1; DGM Österreich, geoland.at; DGM1, Bayerische
> Vermessungsverwaltung – www.geodaten.bayern.de; DGM1, Baden-Württemberg: LGL,
> www.lgl-bw.de, dl-de/by-2-0; RGEAlti, Institut National de l'information géographique et
> forestière (original data download reference, "mise à jour du juillet 2023").

The 2024 edition names EU-DEM ("provided under COPERNICUS by the European Union and ESA, all
rights reserved") instead of the Baden-Württemberg credit. Use the wording that matches the
edition you downloaded; swisstopo's product page is the authority.

Contours, slope bands and hill shading are derived from this model, so a map that contains them
needs this credit. A map built without `--dem-dir`, `--contours` and `--slope-classes` does not.

## Where the credit goes

The duty applies when you **publish or pass on** a map, or images of it. For a map you keep and
use on your own watch, nothing is required and nothing is shown on the device.

If you share a map file or images of it, add the credit text above with it. You can also store a
short credit inside the map, shown in the device's map information:

```bash
uv run swisstopo-garmin build data/build/ch.osm -o ch.img --copyright "(c) swisstopo"
```

That field is short, so the full swissALTIRegio credit still has to accompany the file.

## Not covered

- **mkgmap** and **mkgmap-splitter** (GPL-2.0) are run as separate programs and not
  bundled, so their licence does not apply to this code or to the maps.
- Python dependencies keep their own licences (see `uv.lock`).
- The hut and place names come from swissTLM3D; no OpenStreetMap data is used.
