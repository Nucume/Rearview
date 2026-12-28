<p align="center"><img src="src/rearview/data/io.github.nucume.Rearview.svg" width="112" alt=""></p>
<h1 align="center">Rearview</h1>

Instant replay for Linux. Rearview keeps the last few minutes of your screen in
memory, and when something funny happens you press a shortcut and keep it,
like ShadowPlay on Windows.

The recording itself is done by
[GPU Screen Recorder](https://git.dec05eba.com/gpu-screen-recorder/about/) on your
graphics card, so it costs almost no performance. Rearview adds the parts around it:
global shortcuts, notifications, a clip browser and Discord-friendly sharing, in a
native Qt Quick window with a tray icon.

> **Status:** public beta (0.2). Tested on KDE Plasma 6 (Wayland) with an NVIDIA GPU;
> other desktops and GPUs should work but are untested. Expect rough edges.

![The Clips page: a list of saved replays, a preview and the Share box](docs/screenshots/clips.png)

| Replay | Share menu (KDE Plasma) | Settings |
| --- | --- | --- |
| ![Replay page with the buffer and save buttons](docs/screenshots/replay.png) | ![KDE share menu with KDE Connect, Bluetooth, email and more](docs/screenshots/share.png) | ![Capture settings](docs/screenshots/settings.png) |

<sub>Shown with KDE Plasma's Breeze Dark theme and demo clips.</sub>

## How it works

```
 hotkey (portal) ─┐
 rearview save ───┼─► rearview daemon ──signals──► gpu-screen-recorder (replay buffer in RAM)
 window / tray ───┘        ▲  D-Bus                        │
                           └──── "saved <path>" ◄──────────┘ (-sc hook)
```

- **`rearview daemon`** runs in the background, starts GPU Screen Recorder in
  replay mode and owns the shortcuts and notifications. It exports
  `io.github.nucume.Rearview` on the session bus.
- **`rearview`** opens the window and tray icon. It is only a client: closing it
  keeps the replay buffer running.
- **Sharing** never posts anything. *Copy and open Discord* puts the clip on the
  clipboard and brings up the Discord app; you paste and press Enter yourself, so
  there is no Discord login, bot or webhook. *Copy file* only copies, *Open with…*
  asks the desktop for an app, and on KDE Plasma *Share…* opens the system share
  menu (KDE Connect, Bluetooth, email, Nextcloud…). With a size chosen (20 MB
  for free accounts, 50 MB for Nitro Basic), clips that are too big or not H.264 are
  re-encoded with ffmpeg first, so Discord can preview them; *Original* sends the
  file as it is.

## Requirements

- Linux with Wayland or X11
- [GPU Screen Recorder](https://git.dec05eba.com/gpu-screen-recorder/about/)
  (`gpu-screen-recorder` on Arch/CachyOS)
- Python 3.11+, PySide6 with Qt Multimedia, [dbus-fast](https://github.com/Bluetooth-Devices/dbus-fast)
- ffmpeg, for compressing clips
- xdg-desktop-portal with GlobalShortcuts support for hotkeys (KDE Plasma 6, recent GNOME)

## Run from source (Arch / CachyOS)

```sh
sudo pacman -S --needed python pyside6 qt6-multimedia python-dbus-fast gpu-screen-recorder ffmpeg
git clone https://github.com/Nucume/Rearview.git && cd Rearview
PYTHONPATH=src python -m rearview          # opens the window and starts the daemon
```

Use the distribution's `pyside6` rather than the pip wheel: only the system Qt
picks up the Breeze style and Plasma integration.

The Global Shortcuts portal identifies apps by their `.desktop` file. Without
one installed, Plasma files Rearview's shortcuts under whatever started the
daemon (your terminal or IDE). GLib also ignores a `.desktop` file whose `Exec`
program does not exist, so when running from source install Rearview into a
venv and point a copy of the file at it:

```sh
python -m venv --system-site-packages .venv && .venv/bin/pip install --no-deps -e .
sed "s|^Exec=rearview|Exec=$PWD/.venv/bin/rearview|" data/io.github.nucume.Rearview.desktop \
  > ~/.local/share/applications/io.github.nucume.Rearview.desktop
.venv/bin/rearview daemon -v
```

Remove that copy again if you later install the package.

## Install

First install **GPU Screen Recorder** and **ffmpeg** from your distribution;
Rearview drives them but does not bundle them.

- **AppImage:** download `Rearview-x86_64.AppImage` from the
  [Releases](https://github.com/Nucume/Rearview/releases), `chmod +x` it and run it.
  On first start it adds itself to your app menu (needed for the shortcuts portal),
  and the entry follows the file if you move it. It uses Qt's own style and has no
  KDE share menu; the other share buttons work.
- **Arch / CachyOS:** the release has a ready package (`sudo pacman -U rearview-*.pkg.tar.zst`),
  or `cd packaging/arch && makepkg -si` builds one from your checkout. Then optionally
  `systemctl --user enable --now rearview.service` to start the replay buffer with
  your session.
- **Build the AppImage yourself:** `packaging/appimage/build-appimage.sh` (see the
  notes at the top of the script).

## Shortcuts

Rearview registers these through the desktop's Global Shortcuts portal. Your
desktop asks once to approve them; on KDE Plasma you change them in
*System Settings → Keyboard → Shortcuts*.

| Action | Suggested key | Command |
| --- | --- | --- |
| Save last 30 s | Ctrl+Shift+F9 | `rearview save 30` |
| Save last 1 min | Ctrl+Shift+F10 | `rearview save 60` |
| Save whole buffer | Ctrl+Shift+F11 | `rearview save full` |
| Pause or resume | Ctrl+Shift+F12 | `rearview toggle-pause` |

On compositors without the portal, bind the commands yourself, for example in Hyprland:

```
bind = CTRL SHIFT, F9, exec, rearview save 30
```

## Configuration

Settings live in `~/.config/rearview/config.toml` and are editable in the
window. Clips go to `~/Videos/Rearview` by default.

## Development

```sh
PYTHONPATH=src python -m pytest -q   # uses a fake gpu-screen-recorder
ruff check src tests
```

## Roadmap

- [ ] Test the window, tray and portal shortcuts on Plasma and GNOME
- [ ] Trim clips before sharing
- [ ] Auto-save on loud moments (mic or game audio spike)
- [ ] Thumbnails in the clip list
- [x] A tested AppImage
- [ ] AUR package

## Licence

GPL-3.0-or-later. See [LICENSE](LICENSE).
