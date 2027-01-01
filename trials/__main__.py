import argparse
import logging
import sys
from pathlib import Path

from trials.pipeline import PipelineError, update
from trials.registry import Registry, RegistryError


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m trials")
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("update", help="get new data, check it and publish it")
    command.add_argument("--full", action="store_true", help="download everything again")
    command.add_argument("--data-dir", type=Path, default=Path("data"))
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    try:
        release = update(Registry(), args.data_dir, full=args.full)
    except (PipelineError, RegistryError) as error:
        print(f"Nothing was published: {error}", file=sys.stderr)
        return 1
    print(f"Report: {release / 'report.html'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
