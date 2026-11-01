# SPDX-License-Identifier: GPL-3.0-or-later
"""Command line: `rearview` opens the window, subcommands control the daemon."""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys

from . import __version__
from .dbus_api import SAVE_LENGTHS


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rearview",
        description="Instant replay for Linux. Without a command, opens the Rearview window.",
    )
    parser.add_argument("--version", action="version", version=f"Rearview {__version__}")
    parser.add_argument("--show-clip", metavar="PATH", help="open the window on this clip")
    parser.add_argument("--hidden", action="store_true", help="start in the tray")
    parser.add_argument("-v", "--verbose", action="store_true", help="log more")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")

    daemon = sub.add_parser("daemon", help="run the background service")
    daemon.add_argument("--gsr", default=os.environ.get("REARVIEW_GSR", "gpu-screen-recorder"),
                        help="gpu-screen-recorder binary to use")

    save = sub.add_parser("save", help="save a replay (bind this to a key)")
    save.add_argument("length", nargs="?", default="full", choices=SAVE_LENGTHS,
                      help="seconds to save, or 'full' for the whole buffer (default)")

    sub.add_parser("pause", help="pause the replay buffer")
    sub.add_parser("resume", help="resume the replay buffer")
    sub.add_parser("toggle-pause", help="pause or resume")
    sub.add_parser("status", help="print the daemon's status as JSON")
    sub.add_parser("quit", help="stop the background service")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s: %(message)s",
    )

    if args.command == "daemon":
        from .daemon.main import run_daemon

        return run_daemon(args.gsr)

    if args.command is not None:
        return _client_command(args)

    from .gui.app import run_gui

    return run_gui(show_clip=args.show_clip, hidden=args.hidden)


def _client_command(args: argparse.Namespace) -> int:
    from .client import call
    from .daemon.dbus_util import CallError

    try:
        if args.command == "save":
            if not call("SaveReplay", "s", [args.length])[0]:
                print("Rearview is not recording, nothing saved.", file=sys.stderr)
                return 1
        elif args.command == "pause":
            call("SetPaused", "b", [True])
        elif args.command == "resume":
            call("SetPaused", "b", [False])
        elif args.command == "toggle-pause":
            call("TogglePause")
        elif args.command == "status":
            print(json.dumps(json.loads(call("Status")[0]), indent=2))
        elif args.command == "quit":
            call("Quit")
    except (CallError, OSError) as exc:
        print(f"Could not reach the Rearview daemon: {exc}", file=sys.stderr)
        return 1
    return 0
