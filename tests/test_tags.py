from swisstopo_garmin import tags as T


def test_mountain_trail() -> None:
    t = T.road_tags({"objektart": "1m Weg", "wanderwege": "Bergwanderweg", "belagsart": "Natur"})
    assert t == {"highway": "path", "sac_scale": "mountain_hiking"}


def test_motorway_bridge_with_layer() -> None:
    t = T.road_tags({"objektart": "Autobahn", "kunstbaute": "Bruecke", "stufe": 1})
    assert t is not None
    assert t["bridge"] == "yes" and t["layer"] == "1" and t["highway"] == "motorway"


def test_steps_and_skipped() -> None:
    assert T.road_tags({"objektart": "1m Weg", "kunstbaute": "Treppe"})["highway"] == "steps"  # type: ignore[index]
    assert T.road_tags({"objektart": "Autozug"}) is None


def test_peak_height_and_lift() -> None:
    assert T.name_point_tags({"objektart": "Gipfel", "name": "Piz X", "hoehe": 3012.4}) == {
        "natural": "peak",
        "name": "Piz X",
        "ele": "3012",
    }
    assert T.aerialway_tags({"objektart": "Gondelbahn", "ausser_betrieb": "Wahr"}) is None
    assert T.aerialway_tags({"objektart": "Sesselbahn"}) == {"aerialway": "chair_lift"}


def test_skitour_grade_bands() -> None:
    assert T.skitour_tags({"difficulty": 5.0}) == {"swisstopo:skitour": "easy"}  # WS+
    assert T.skitour_tags({"difficulty": 7.0}) == {"swisstopo:skitour": "moderate"}  # ZS
    assert T.skitour_tags({"difficulty": 9.0}) == {"swisstopo:skitour": "hard"}  # S-
    assert T.skitour_tags({"difficulty": float("nan")}) == {"swisstopo:skitour": "unknown"}
    assert T.skitour_tags({"difficulty": None}) == {"swisstopo:skitour": "unknown"}


def test_underground_streams_are_dropped() -> None:
    assert (
        T.waterway_tags({"objektart": "Fliessgewaesser", "verlauf": "Unterirdisch bestimmt"})
        is None
    )
    assert T.waterway_tags({"objektart": "Fliessgewaesser", "verlauf": "Oberirdisch"}) == {
        "waterway": "stream"
    }


def test_through_roads_are_promoted_by_traffic_significance() -> None:
    main = T.road_tags({"objektart": "8m Strasse", "verkehrsbedeutung": "Durchgangsstrasse"})
    link = T.road_tags({"objektart": "6m Strasse", "verkehrsbedeutung": "Verbindungsstrasse"})
    plain = T.road_tags({"objektart": "6m Strasse", "verkehrsbedeutung": "k_W"})
    narrow = T.road_tags({"objektart": "3m Strasse", "verkehrsbedeutung": "Durchgangsstrasse"})
    assert main is not None and main["highway"] == "primary"
    assert link is not None and link["highway"] == "secondary"
    assert plain is not None and plain["highway"] == "unclassified"
    assert narrow is not None and narrow["highway"] == "service"  # too narrow to promote


def test_huts_are_classified_by_name_and_use() -> None:
    inn = {"nutzung": "Gasthof abgelegen", "name": "Restaurant Alpenblick"}
    club_hut = {"nutzung": "Gasthof abgelegen", "name": "Spitzmeilenhütte SAC"}
    shelter = {"nutzung": "Schutzhuette", "name": "Chrishütte"}
    assert T.building_poi_tags(inn) == {"amenity": "restaurant", "name": "Restaurant Alpenblick"}
    assert T.building_poi_tags(club_hut) == {
        "tourism": "alpine_hut",
        "name": "Spitzmeilenhütte SAC",
    }
    assert T.building_poi_tags(shelter) == {"tourism": "wilderness_hut", "name": "Chrishütte"}
    # unclassified buildings count only with a club suffix, so private alp huts stay off the map
    assert T.building_poi_tags({"nutzung": None, "name": "Cabane de Moiry CAS"}) == {
        "tourism": "alpine_hut",
        "name": "Cabane de Moiry CAS",
    }
    assert T.building_poi_tags({"nutzung": None, "name": "Alphütte Obersäss"}) is None


def test_settlements_by_population_class() -> None:
    def st(kind: str, cls: str, name: str = "X") -> dict[str, str] | None:
        return T.settlement_tags({"objektart": kind, "einwohnerkategorie": cls, "name": name})

    assert st("Ort", "> 100'000", "Luzern | Lucerna | Lucerne") == {
        "place": "city",
        "name": "Luzern",
    }
    assert st("Ort", "10'000 bis 49'999") == {
        "place": "town",
        "name": "X",
        "swisstopo:size": "large",
    }
    assert st("Ort", "2'000 bis 9'999") == {"place": "town", "name": "X"}
    assert st("Ort", "100 bis 999")["place"] == "village"  # type: ignore[index]
    assert st("Ort", "< 20", "Kleine Scheidegg")["place"] == "locality"  # type: ignore[index]
    assert st("Quartier", "2'000 bis 9'999") is None
