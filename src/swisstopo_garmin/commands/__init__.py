"""One module per subcommand, each with NAME, HELP, add_arguments(parser) and run(args)."""

from swisstopo_garmin.commands import build, convert, fetch, hgt, preview

COMMANDS = (convert, fetch, preview, hgt, build)

__all__ = ["COMMANDS"]
