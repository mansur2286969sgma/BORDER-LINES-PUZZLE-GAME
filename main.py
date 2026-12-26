"""Entry point for BORDER LINES — a logic puzzle about real visas and borders."""

# /// script
# dependencies = ["pygame-ce"]
# ///

import argparse
import asyncio
import os
import sys
from typing import List, Optional

from game.app import Game
from game.core.loader import DataLoadError
from game.systems.web import IS_WEB


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    """Parse command-line options for developer shortcuts."""
    parser = argparse.ArgumentParser(
        prog="BORDER LINES",
        description="BORDER LINES: a 2D logic puzzle about visas and borders.",
    )
    parser.add_argument(
        "--unlock-all",
        action="store_true",
        help="Unlock all Traveler levels and the Border Officer campaign immediately.",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Reset saved progress and star ratings back to default.",
    )
    return parser.parse_args(argv)


async def main(argv: Optional[List[str]] = None) -> int:
    """Parse arguments, initialize the Game controller, and start the main loop."""
    args = parse_args(argv)
    project_root = os.path.dirname(os.path.abspath(__file__))
    try:
        app = Game(
            project_root=project_root,
            unlock_all=args.unlock_all,
            reset_progress=args.reset,
        )
        await app.run()
        return 0
    except DataLoadError as exc:
        sys.stderr.write(f"[DATA ERROR] Failed to load game configuration:\n  {exc}\n")
        return 1


if __name__ == "__main__":
    if IS_WEB:
        asyncio.run(main([]))  # the browser owns the loop: no exit code, no command line
    else:
        try:
            sys.exit(asyncio.run(main()))
        except KeyboardInterrupt:
            pass
