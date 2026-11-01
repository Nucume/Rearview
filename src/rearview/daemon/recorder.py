# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs gpu-screen-recorder in replay mode and talks to it with signals.

GPU Screen Recorder keeps the replay buffer itself. Rearview only starts it,
sends signals to save, and learns the saved file's path through the `-sc`
hook: a tiny shell script that writes "<kind>\\t<path>" into a FIFO that this
class reads. Nothing here polls or touches video data.

GPU Screen Recorder names clips by the second, so two saves in the same second
would overwrite each other. It therefore saves into a hidden staging folder
inside the clips folder, and the hook moves each clip out, adding _2, _3...
when the name is taken.

Signals (from the gpu-screen-recorder man page):
  SIGUSR1       save the whole replay buffer
  SIGRTMIN+1..6 save the last 10 s, 30 s, 60 s, 5 min, 10 min, 30 min
  SIGINT        stop (in replay mode, without saving)
Replay mode has no pause signal, so pausing means stopping the process.
"""

from __future__ import annotations

import asyncio
import logging
import os
import shlex
import shutil
import signal
import stat
import time
from collections import deque
from collections.abc import Callable
from pathlib import Path

from ..config import Config

log = logging.getLogger(__name__)

SAVE_SIGNALS: dict[str, int] = {
    "10": signal.SIGRTMIN + 1,
    "30": signal.SIGRTMIN + 2,
    "60": signal.SIGRTMIN + 3,
    "300": signal.SIGRTMIN + 4,
    "full": signal.SIGUSR1,
}

STAGING_DIR = ".saving"

RESTART_LIMIT = 3
RESTART_WINDOW = 60.0


def build_command(cfg: Config, hook_script: Path, binary: str) -> list[str]:
    c = cfg.capture
    cmd = [
        binary,
        "-w", c.source,
        "-c", "mp4",
        "-f", str(c.fps),
        "-r", str(c.buffer_seconds),
        "-k", c.codec,
        "-q", c.quality,
        "-replay-storage", c.replay_storage,
        "-cursor", "yes" if c.cursor else "no",
        "-o", str(cfg.output.path / STAGING_DIR),
        "-sc", str(hook_script),
    ]
    audio = [name for name, on in (("default_output", c.game_audio),
                                   ("default_input", c.microphone)) if on]
    if audio:
        # One merged track: Discord and most players only play the first track.
        cmd += ["-a", "|".join(audio)]
    return cmd


class Recorder:
    """One gpu-screen-recorder process. States: stopped, starting, recording, error."""

    def __init__(
        self,
        cfg: Config,
        *,
        binary: str = "gpu-screen-recorder",
        runtime_dir: Path,
        on_saved: Callable[[str, str], None] | None = None,
        on_state: Callable[[], None] | None = None,
    ) -> None:
        self.cfg = cfg
        self.binary = binary
        self.runtime_dir = Path(runtime_dir)
        self.restart_delay = 2.0
        self.state = "stopped"
        self.error = ""
        self.started_at = 0.0
        self._on_saved = on_saved or (lambda path, kind: None)
        self._on_state = on_state or (lambda: None)
        self._proc: asyncio.subprocess.Process | None = None
        self._watch_task: asyncio.Task | None = None
        self._stopping = False
        self._restarts: deque[float] = deque()
        self._fifo_r: int | None = None
        self._fifo_w: int | None = None
        self._fifo_buf = b""

    @property
    def fifo_path(self) -> Path:
        return self.runtime_dir / "saved.fifo"

    @property
    def hook_path(self) -> Path:
        return self.runtime_dir / "on-save.sh"

    @property
    def running(self) -> bool:
        return self._proc is not None and self._proc.returncode is None

    # -- lifecycle -------------------------------------------------------

    async def start(self) -> None:
        if self.running:
            return
        exe = shutil.which(self.binary)
        if exe is None:
            self._set_state("error", f"{self.binary} was not found. Install GPU Screen Recorder.")
            return
        self._prepare_runtime()
        (self.cfg.output.path / STAGING_DIR).mkdir(parents=True, exist_ok=True)
        cmd = build_command(self.cfg, self.hook_path, exe)
        log.info("starting %s", shlex.join(cmd))
        self._stopping = False
        self._set_state("starting")
        try:
            self._proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
                start_new_session=True,
            )
        except OSError as exc:
            self._set_state("error", str(exc))
            return
        self.started_at = time.time()
        self._watch_task = asyncio.create_task(self._watch(self._proc))
        self._set_state("recording")

    async def stop(self, final_state: str = "stopped") -> None:
        self._stopping = True
        proc = self._proc
        if proc is not None and proc.returncode is None:
            proc.send_signal(signal.SIGINT)
            try:
                await asyncio.wait_for(proc.wait(), 5)
            except TimeoutError:
                log.warning("gpu-screen-recorder did not stop, killing it")
                proc.kill()
                await proc.wait()
        task = self._watch_task
        if task is not None and task is not asyncio.current_task():
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        self._watch_task = None
        self._proc = None
        self.started_at = 0.0
        self._set_state(final_state)

    async def close(self) -> None:
        await self.stop()
        self._close_fifo()

    def save(self, length: str = "full") -> bool:
        """Ask gpu-screen-recorder to save. The path arrives later via on_saved."""
        sig = SAVE_SIGNALS.get(length)
        if sig is None:
            raise ValueError(f"unknown replay length {length!r}")
        if self.state != "recording" or not self.running:
            return False
        assert self._proc is not None
        self._proc.send_signal(sig)
        return True

    # -- internals -------------------------------------------------------

    def _set_state(self, state: str, error: str = "") -> None:
        if (state, error) != (self.state, self.error):
            self.state, self.error = state, error
            self._on_state()

    def _prepare_runtime(self) -> None:
        self.runtime_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        fifo = self.fifo_path
        if fifo.exists() and not stat.S_ISFIFO(fifo.stat().st_mode):
            fifo.unlink()
        if not fifo.exists():
            os.mkfifo(fifo, 0o600)
        self.hook_path.write_text(
            "#!/bin/sh\n"
            "# Generated by Rearview. GPU Screen Recorder runs this after each save\n"
            "# with the clip's path and kind. Move the clip out of the staging folder,\n"
            "# adding _2, _3... if a clip saved in the same second has the name.\n"
            f"dir={shlex.quote(str(self.cfg.output.path))}\n"
            'name=${1##*/}\n'
            'stem=${name%.*}\n'
            'ext=${name##*.}\n'
            'dest=$dir/$name\n'
            'n=2\n'
            'while [ -e "$dest" ]; do dest=$dir/${stem}_$n.$ext; n=$((n + 1)); done\n'
            'mv -- "$1" "$dest" || dest=$1\n'
            f"printf '%s\\t%s\\n' \"$2\" \"$dest\" > {shlex.quote(str(fifo))}\n",
            encoding="utf-8",
        )
        self.hook_path.chmod(0o700)
        if self._fifo_r is None:
            self._fifo_r = os.open(fifo, os.O_RDONLY | os.O_NONBLOCK)
            # Keep a writer open ourselves so the reader never sees end-of-file
            # between saves.
            self._fifo_w = os.open(fifo, os.O_WRONLY | os.O_NONBLOCK)
            asyncio.get_running_loop().add_reader(self._fifo_r, self._read_fifo)

    def _close_fifo(self) -> None:
        if self._fifo_r is not None:
            try:
                asyncio.get_running_loop().remove_reader(self._fifo_r)
            except RuntimeError:
                pass
            os.close(self._fifo_r)
            self._fifo_r = None
        if self._fifo_w is not None:
            os.close(self._fifo_w)
            self._fifo_w = None

    def _read_fifo(self) -> None:
        assert self._fifo_r is not None
        try:
            chunk = os.read(self._fifo_r, 65536)
        except BlockingIOError:
            return
        self._fifo_buf += chunk
        while b"\n" in self._fifo_buf:
            line, self._fifo_buf = self._fifo_buf.split(b"\n", 1)
            kind, _, path = line.decode(errors="replace").partition("\t")
            if path:
                log.info("saved %s (%s)", path, kind)
                self._on_saved(path, kind)

    async def _watch(self, proc: asyncio.subprocess.Process) -> None:
        tail: deque[str] = deque(maxlen=20)
        assert proc.stderr is not None
        async for raw in proc.stderr:
            line = raw.decode(errors="replace").rstrip()
            if line:
                tail.append(line)
                log.debug("gpu-screen-recorder: %s", line)
        code = await proc.wait()
        if self._stopping or proc is not self._proc:
            return
        reason = tail[-1] if tail else f"exited with code {code}"
        log.warning("gpu-screen-recorder stopped unexpectedly: %s", reason)
        now = time.monotonic()
        self._restarts.append(now)
        while self._restarts and now - self._restarts[0] > RESTART_WINDOW:
            self._restarts.popleft()
        self._proc = None
        self.started_at = 0.0
        if len(self._restarts) <= RESTART_LIMIT:
            self._set_state("starting", reason)
            await asyncio.sleep(self.restart_delay)
            if not self._stopping:
                await self.start()
        else:
            self._set_state("error", f"GPU Screen Recorder keeps stopping: {reason}")
