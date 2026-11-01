# SPDX-License-Identifier: GPL-3.0-or-later
"""Names shared by the daemon, the GUI and the command-line client.

Interface io.github.nucume.Rearview1, exported at OBJECT_PATH:

  SaveReplay(s length) -> b     length: "10", "30", "60", "300" or "full"
  SetPaused(b paused)
  TogglePause()
  Status() -> s                 JSON object, see rearview.daemon.core.Core.status
  ReloadConfig()                re-reads config.toml and restarts the recorder
  Quit()

  signal ClipSaved(s path)
  signal StatusChanged(s json)
"""

BUS_NAME = "io.github.nucume.Rearview"
OBJECT_PATH = "/io/github/nucume/Rearview"
INTERFACE = "io.github.nucume.Rearview1"

SAVE_LENGTHS = ("10", "30", "60", "300", "full")
