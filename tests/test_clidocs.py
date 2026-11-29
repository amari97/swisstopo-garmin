"""docs/cli.md is generated from the argparse definitions and must not go stale."""

from swisstopo_garmin.clidocs import DOC_PATH, render
from swisstopo_garmin.commands import COMMANDS


def test_cli_reference_is_up_to_date() -> None:
    assert DOC_PATH.read_text(encoding="utf-8") == render(), (
        "docs/cli.md is stale: run `uv run python -m swisstopo_garmin.clidocs`"
    )


def test_every_command_and_option_appears_in_the_reference() -> None:
    text = render()
    for c in COMMANDS:
        assert f"## `{c.NAME}`" in text
    assert "`--bbox BBOX`" in text and "`--slope-classes`" in text and "`[osm]`" in text
