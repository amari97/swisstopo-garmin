# Extending the map

Most changes touch one of four places. [`data-model.md`](data-model.md) shows how they fit
together and which rules exist today.

## Adding a layer

For example, wildlife zones:

1. `tags/`: a pure function from a row's attributes to OSM tags (return `None` to drop the row).
2. `layers/`: a `LayerSpec` for a GeoPackage layer, or a new `Source` class if the data is
   derived. Register it in `layers/tlm.py` or `layers/winter.py`, or in `build_sources`.
3. `garmin/styles/swisstopo/{lines,polygons,points}`: a rule from the tag to a Garmin type.
4. `garmin/style.py`: the colour and width for that type. A test checks that the rules and the
   style stay in sync.

Nothing in `convert.py` needs to change: it only moves batches of geometries and tags from
sources to the OSM writer.

## Changing the look

Colours, widths and dash patterns live in `garmin/style.py`, which generates the TYP file and
drives the preview. Zoom thresholds live in the mkgmap rules (`resolution N`). After a change:

```bash
uv run swisstopo-garmin convert data/tlm/*.gpkg -o data/build/test.osm \
    --bbox 2780000,1185000,2788000,1192000      # a few km around Davos
uv run swisstopo-garmin preview data/build/test.osm -o preview.png
```

The preview approximates the Garmin renderer. Confirm the final look on the watch or in
BaseCamp / QMapShack.

## Adding a command

Create `commands/<name>.py` with `NAME`, `HELP`, `add_arguments(parser)` and `run(args)`, then
list it in `commands/__init__.py`. Also add it to `order` and `NOTES` in `clidocs.py`, then
regenerate the reference:

```bash
uv run python -m swisstopo_garmin.clidocs
```

`tests/test_clidocs.py` fails while `docs/cli.md` is out of date.

## Before sending a change

```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy
uv run pytest --cov
```
