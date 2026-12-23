<p align="center"><img src="docs/logo.png" width="96" alt="Echoz"></p>

<h1 align="center">Echoz</h1>

<p align="center"><b>Per-app volume control for Windows with global hotkeys — built for gaming.</b><br>
Turn Spotify or Discord down without leaving your game, and without touching the game's own volume.</p>

<p align="center"><a href="https://proskilah.github.io/echoz/"><b>Website</b></a> · <a href="https://github.com/proskilah/echoz/releases/latest/download/Echoz.exe"><b>Download Echoz.exe</b></a></p>

<p align="center">
  <a href="https://github.com/proskilah/echoz/releases/latest"><img alt="Download" src="https://img.shields.io/github/v/release/proskilah/echoz?label=download&style=for-the-badge&color=8B5CF6"></a>
  <img alt="Windows 10/11" src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?style=for-the-badge&logo=windows">
  <a href="https://github.com/proskilah/echoz/actions/workflows/build.yml"><img alt="Build" src="https://img.shields.io/github/actions/workflow/status/proskilah/echoz/build.yml?branch=master&style=for-the-badge"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-22C55E?style=for-the-badge"></a>
</p>

---

## Why Echoz?

You're mid-match and the music is too loud, or your friends on Discord are drowning out the footsteps. Lowering the
system volume doesn't help (the game gets quieter too), and alt-tabbing to the Windows mixer gets you killed.

With Echoz:

1. Press **Insert** to turn control on.
2. Press an app's key (for example **S** for Spotify) to select it.
3. Your keyboard's or headset's **Vol + / Vol −** keys now change **only that app's volume**.

Works with **SteelSeries Sonar** and any multi-output setup (VB-Cable, Voicemeeter…): Echoz finds apps on every audio
output, not just the default one.

![Mixer](docs/mixer.png)

## Features

| | |
|---|---|
| **Mixer** | Volume, mute and a live level meter for every app, with its real icon. |
| **Scenes** | Save every app's volume as a scene ("Match", "Music", "Stream") and switch them all with one key. Apps that open later get their volume too. |
| **Microphone mute** | One hotkey mutes your mic system-wide — works even with Echoz paused. The tray icon shows a red badge while it's muted. |
| **Auto-enable with games** | Echoz turns on when your game starts playing audio and pauses when it closes. |
| **Global hotkeys** | Enable/pause, pick an app, volume up/down, next/previous app, mute, focus mode and media keys. Supports combos (`Ctrl+Shift+S`…). |
| **Focus mode** | Mutes everything except the app you're controlling — and only un-mutes what it muted. |
| **Media control** | Play/pause, next and previous sent straight to the app you choose (e.g. Spotify), even when it isn't focused. Optional on-screen notifications for song changes (with album art) and play/pause. |
| **App history** | Remembers every app that has played audio, so you can set up CS2 before launching it. |
| **Icons** | Real high-resolution icon from each `.exe`, or search Google Images and paste — it's resized automatically. |
| **Ducking** | When someone talks on Discord, Spotify lowers itself and comes back when they stop. |
| **On-screen display** | Windows 11-style overlay on the game's monitor. Never steals focus. |
| **Tray icon** | Shows the app you control with a ring that reflects its volume. |
| **Auto-update** | Checks GitHub for new versions and updates itself. Your settings are kept. |
| **Smart while typing** | Pressing an app's key in the middle of a chat message still selects it, but doesn't pop up the volume bar. |
| **Backup** | Export and import all your hotkeys, apps, scenes and settings in one file. |

![Scenes](docs/scenes.png)

![Ducking](docs/ducking.png)

![On-screen display and tray icons](docs/osd_tray.png)

| Seen before | Icon picker |
|---|---|
| ![](docs/history.png) | ![](docs/icon_picker.png) |

## Install

Download **`Echoz.exe`** from [Releases](https://github.com/proskilah/echoz/releases/latest) and run it — no installer
needed. From version 8.1 on, Echoz updates itself (Settings → Updates).

The interface is available in **English** and **Spanish** (Settings → Language).

> Settings from older versions (`%USERPROFILE%\.echoz\config.json`) are imported automatically on first launch.

## FAQ

**The overlay doesn't show over my game.** Games in *exclusive fullscreen* draw over everything. Switch the game to
*borderless windowed* / *fullscreen windowed*.

**My volume keys still change the system volume.** Volume keys are only captured while control is **on** and an app
is selected. Press your toggle key (Insert by default) and select an app first.

**Does Echoz interact with my games?** Echoz never reads or modifies game memory. It only uses Windows' public audio
and keyboard APIs — the same ones the Windows volume mixer and media keys rely on.

## Where Echoz comes from

Echoz began in February 2025 as **[Echoz Sound Mixer](https://github.com/proskilah/Echoz-SoundMixer)**, a small prototype
published in its own repository (versions 1.0 to 2.0). This repository continues that project: since version 8 it's a full
rewrite with a new interface and engine. All new versions come out here, and the old repository stays up as history.

## Development

```bash
pip install -r requirements-dev.txt
python -m echoz            # run
python -m echoz --demo     # UI with simulated audio (works on any OS)
pytest -q                  # tests
pyinstaller echoz.spec     # builds dist/Echoz.exe
```

Every push to `master` builds `Echoz.exe` with GitHub Actions and runs the test suite on Windows. Publishing a
release on GitHub attaches the `.exe` automatically.

### Project layout

```
echoz/
  core/              logic, no UI
    audio.py           per-app audio sessions across all outputs (pycaw)
    audio_service.py   audio thread: volume, focus, ducking, automatic recovery
    hotkeys.py         global low-level keyboard hook with watchdog
    media.py           media control and now-playing (Windows SMTC)
    ducking.py         ducking engine (pure logic, unit-tested)
    history.py         apps seen before
    updates.py         self-updater (GitHub Releases)
    controller.py      state and actions
  ui/                interface (PySide6)
  config.py          settings + migration from v7
legacy/echoz_v7.py   previous Tkinter version, for reference
```

## Support

If Echoz is useful to you, consider giving it a ⭐ — it helps other gamers find it.

Found a bug or have an idea? [Open an issue](https://github.com/proskilah/echoz/issues/new/choose) — see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE) © proskilah
