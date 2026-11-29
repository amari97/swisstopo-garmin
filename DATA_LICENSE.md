# Data licensing and attribution

## Summary

- The **code** in this repository is MIT-licensed (see [`LICENSE`](LICENSE)). It contains no
  swisstopo data.
- The **maps it builds** (`.img`, `.osm` and preview images) are derived from swisstopo datasets
  and carry swisstopo's terms of use, not the MIT licence.
- swisstopo's free geodata may be used, processed, distributed and used commercially. The one
  condition is a **source reference** whenever a map or an image of it is published or passed on.
- For a map you keep and use on your own watch, nothing is required.

*Reviewed on 2026-11-29 against swisstopo's
[terms of use for free geodata](https://www.swisstopo.admin.ch/en/terms-of-use-free-geodata-and-geoservices)
and the swissALTIRegio product page. Terms can change; check the current wording before you
redistribute a map. This note is not legal advice.*

## Terms of use

swisstopo states that its free geodata "may be used, distributed and made accessible" and "may be
enriched and processed and also used commercially", and that "a reference to the source is
mandatory" in digital and analogue publications and in any dissemination. The general terms of
the Federal Spatial Data Infrastructure (geo.admin.ch/terms-of-use) also apply, and swisstopo may
restrict excessive use of its download services.

## Datasets and required credit

| Dataset | Used for | Required credit |
|---|---|---|
| swissTLM3D | Roads, trails, water, land cover, rail, lifts, buildings, names | `© swisstopo` |
| Ski-tour and snowshoe routes | Winter routes | `© swisstopo` |
| swissALTIRegio | Contours, slope bands, hill shading | See below |

Accepted forms of the swisstopo credit are "Federal Office of Topography swisstopo", "©swisstopo",
or the German, French or Italian name ("Bundesamt für Landestopografie swisstopo", and so on).

### swissALTIRegio

swissALTIRegio has its own source reference because the model includes terrain data from
neighbouring countries. For the 2025 and later editions it reads:

> Bundesamt für Landestopografie swisstopo; Tarquini S., I. Isola, M. Favalli, A. Battistini,
> G. Dotta (2023). TINITALY, a digital elevation model of Italy with a 10 meters cell size
> (Version 1.1). Istituto Nazionale di Geofisica e Vulcanologia (INGV).
> https://doi.org/10.13127/tinitaly/1.1; DGM Österreich, geoland.at; DGM1, Bayerische
> Vermessungsverwaltung – www.geodaten.bayern.de; DGM1, Baden-Württemberg: LGL,
> www.lgl-bw.de, dl-de/by-2-0; RGEAlti, Institut National de l'information géographique et
> forestière (original data download reference, "mise à jour du juillet 2023").

The 2024 edition names EU-DEM ("provided under COPERNICUS by the European Union and ESA, all
rights reserved") in place of the Baden-Württemberg entry. Use the wording that matches the
edition you downloaded; swisstopo's product page is authoritative.

Contours, slope bands and hill shading are derived from this model. A map that contains any of
them needs this credit; a map built without them needs only the swisstopo credit.

## Giving the credit

The duty applies when you publish or pass on a map, or images of it. Add the credit text above to
the file or image. You can also store a short credit inside the map, shown in the device's map
information:

```bash
uv run swisstopo-garmin build data/build/ch.osm -o ch.img --copyright "(c) swisstopo"
```

That field is short, so the full swissALTIRegio credit still has to accompany the file. Without
`--copyright`, the map carries no credit text.

## Other software

- **mkgmap** and **mkgmap-splitter** (GPL-2.0) run as separate programs and are not bundled, so
  their licence does not apply to this code or to the maps.
- Python dependencies keep their own licences (see `uv.lock`).
- No OpenStreetMap data is used.
