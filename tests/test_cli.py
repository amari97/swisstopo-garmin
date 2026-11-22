import pytest

from swisstopo_garmin.cli import build_parser
from swisstopo_garmin.commands import COMMANDS


def test_every_command_is_registered_in_order() -> None:
    assert [c.NAME for c in COMMANDS] == ["convert", "fetch", "preview", "hgt", "build"]
    for c in COMMANDS:
        assert callable(c.add_arguments) and callable(c.run) and c.HELP


def test_convert_options_parse() -> None:
    args = build_parser().parse_args(
        ["convert", "x.gpkg", "--slope-classes", "--contours", "20", "--bbox", "1,2,3,4"]
    )
    assert args.slope_classes and args.contours == 20 and args.bbox == (1.0, 2.0, 3.0, 4.0)
    assert callable(args.run)


def test_removed_cliffs_option_is_rejected() -> None:
    with pytest.raises(SystemExit):
        build_parser().parse_args(["convert", "x.gpkg", "--cliffs", "50"])


def test_bad_bbox_is_rejected() -> None:
    with pytest.raises(SystemExit):
        build_parser().parse_args(["hgt", "--bbox", "1,2,3"])
