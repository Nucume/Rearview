#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Stand-in for gpu-screen-recorder in replay mode, used by the tests.

Handles the same save signals, writes a dummy file into -o and runs the -sc
hook like the real program. Environment knobs:
  FAKE_GSR_READY  path to touch once signal handlers are installed
  FAKE_GSR_FAIL   exit immediately with an error message
  FAKE_GSR_NAME   use this file name for every save, like two real saves in one second
"""

import os
import signal
import subprocess
import sys
from pathlib import Path


def main() -> None:
    args = sys.argv[1:]
    opts = dict(zip(args[::2], args[1::2], strict=False))
    if os.environ.get("FAKE_GSR_FAIL"):
        print("fake gsr: failed to capture monitor", file=sys.stderr, flush=True)
        sys.exit(2)

    out = Path(opts["-o"])
    script = opts.get("-sc")
    count = 0

    def save(signum, _frame):
        nonlocal count
        count += 1
        name = os.environ.get("FAKE_GSR_NAME") or f"Replay_{count}_sig{signum}.mp4"
        path = out / name
        path.write_bytes(f"clip {count}".encode())
        if script:
            subprocess.run([script, str(path), "replay"], check=False)

    for sig in [signal.SIGUSR1] + [signal.SIGRTMIN + i for i in range(1, 7)]:
        signal.signal(sig, save)
    signal.signal(signal.SIGINT, lambda *_: sys.exit(0))
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))

    ready = os.environ.get("FAKE_GSR_READY")
    if ready:
        Path(ready).touch()
    while True:
        signal.pause()


if __name__ == "__main__":
    main()
