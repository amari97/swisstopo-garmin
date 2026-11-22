"""The swissTLM3D layers we use, and how each maps to OSM features."""

from __future__ import annotations

from pathlib import Path

from swisstopo_garmin import tags as T
from swisstopo_garmin.features import Source
from swisstopo_garmin.layers.gpkg import GpkgSource, LayerSpec

BUILDING_MIN_AREA_M2 = 50.0  # ~ small chalets and huts; smaller sheds are dropped

# Buildings that may be huts or inns: classified by use, or named like a hut.
_HUT_FILTER = (
    "nutzung IS NOT NULL OR name LIKE '%hütte%' OR name LIKE '%huette%' "
    "OR name LIKE '%cabane%' OR name LIKE '%capanna%' OR name LIKE '%rifugio%' "
    "OR name LIKE '%chamona%'"
)

TLM_LAYERS: tuple[LayerSpec, ...] = (
    LayerSpec(
        "tlm_strassen_strasse",
        "line",
        (
            "objektart",
            "wanderwege",
            "belagsart",
            "befahrbarkeit",
            "kunstbaute",
            "stufe",
            "name",
            "strassenname",
            "verkehrsbedeutung",
        ),
        T.road_tags,
        where="objektart <> 'Autozug'",
    ),
    LayerSpec(
        "tlm_gewaesser_fliessgewaesser",
        "line",
        ("objektart", "name", "verlauf"),
        T.waterway_tags,
        where=(
            "objektart IN ('Fliessgewaesser','Bisse Suone') "
            "AND verlauf IN ('Oberirdisch','Wasserfall')"
        ),
        simplify_m=4.0,
    ),
    LayerSpec(
        "tlm_oev_uebrige_bahn",
        "line",
        ("objektart", "name", "ausser_betrieb"),
        T.aerialway_tags,
        simplify_m=3.0,
    ),
    LayerSpec(
        "tlm_oev_eisenbahn",
        "line",
        (
            "objektart",
            "verkehrsmittel",
            "standseilbahn",
            "kunstbaute",
            "ausser_betrieb",
            "name",
        ),
        T.railway_tags,
        simplify_m=2.0,
    ),
    LayerSpec(
        "tlm_bb_bodenbedeckung",
        "polygon",
        ("objektart",),
        T.landcover_tags,
        simplify_m=5.0,
        min_area_m2=2_500,
    ),
    LayerSpec(
        "tlm_bauten_gebaeude_footprint",
        "polygon",
        ("objektart",),
        T.building_tags,
        simplify_m=1.5,
        min_area_m2=BUILDING_MIN_AREA_M2,
    ),
    LayerSpec(
        "tlm_bauten_gebaeude_footprint",
        "centroid",
        ("objektart", "nutzung", "name"),
        T.building_poi_tags,
        where=_HUT_FILTER,
    ),
    LayerSpec("tlm_namen_name_pkt", "point", ("objektart", "hoehe", "name"), T.name_point_tags),
    LayerSpec(
        "tlm_namen_siedlungsname_zentrum",
        "point",
        ("objektart", "einwohnerkategorie", "name"),
        T.settlement_tags,
        where="objektart = 'Ort'",
    ),
    LayerSpec("tlm_eo_einzelobjekt", "point", ("objektart", "name"), T.poi_tags),
    LayerSpec("tlm_oev_haltestelle", "point", ("objektart", "name"), T.stop_tags),
)


def tlm_sources(gpkg: Path) -> list[Source]:
    return [GpkgSource(gpkg, spec) for spec in TLM_LAYERS]
