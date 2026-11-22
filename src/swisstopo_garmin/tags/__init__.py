"""Translate swissTLM3D attributes into OSM-style tags that the mkgmap style understands.

Every mapping is a pure function of a row's attributes, so each is easy to test on its own.
A function returns ``None`` to drop a feature.
"""

from swisstopo_garmin.tags.buildings import building_poi_tags, building_tags
from swisstopo_garmin.tags.common import Attrs, Tags
from swisstopo_garmin.tags.landcover import landcover_tags
from swisstopo_garmin.tags.places import name_point_tags, poi_tags, settlement_tags
from swisstopo_garmin.tags.roads import road_tags
from swisstopo_garmin.tags.terrain import contour_tags, slope_tags
from swisstopo_garmin.tags.transport import aerialway_tags, railway_tags, stop_tags
from swisstopo_garmin.tags.water import waterway_tags
from swisstopo_garmin.tags.winter import skitour_tags, snowshoe_tags

__all__ = [
    "Attrs",
    "Tags",
    "aerialway_tags",
    "building_poi_tags",
    "building_tags",
    "contour_tags",
    "landcover_tags",
    "name_point_tags",
    "poi_tags",
    "railway_tags",
    "road_tags",
    "settlement_tags",
    "skitour_tags",
    "slope_tags",
    "snowshoe_tags",
    "stop_tags",
    "waterway_tags",
]
