# Changelog

## 8.1.0
- **Real icons from each `.exe`** (256 px) in the mixer, the on-screen display and the tray. In 8.0 the executable
  path never reached the icon provider, so apps showed a letter instead.
- **Icon picker** with Google Images search: copy or drag any image and it's turned into a 256×256 transparent PNG.
  If an `.exe` can't be read (games with anti-cheat), Echoz looks for the logo online automatically.
- **App history**: every app that plays audio is remembered, so you can set up CS2 (hotkey, icon, pin) without it
  running. New "Seen before" section with search.
- **Media notifications**, each optional: song changes — including when a song ends on its own — with album art,
  and play/pause.
- The on-screen display appears on **the game's monitor** (or the primary one, your choice).
- **In-app updates**: Echoz checks GitHub for new versions, downloads them and restarts by itself (optional; there's
  also a "Check now" button in Settings). Settings are kept.
- Fixed: binding the Play/Pause key itself to "Play / pause" without key blocking sent the command twice.
- Integration tests that run on real Windows (keyboard hook, icons, audio, updater).

## 8.0.0
Complete rewrite with PySide6 (Qt).

- New interface: sidebar, always-visible status card, dark/light theme and accent color.
- New logo, Windows 11-style on-screen display and a tray icon with the app's icon and a volume ring.
- Custom keyboard hook with a watchdog: no more "dead" hotkeys after booting the PC.
- Media control through the Windows API, targeted at the chosen app; shows the current song.
- Redesigned ducking: multiple voice and music apps, live meter, guaranteed volume restore.
- New hotkeys: next/previous app, mute app, combos with Ctrl/Shift/Alt/Win.
- Real executable icons, with optional custom icons.
- Auto-save; migration of v7 settings.
- Single instance, error log at `%USERPROFILE%\.echoz\echoz.log`.
- Automatic `Echoz.exe` build on GitHub Actions.

## 7.1
Last Tkinter version (source recovered from the executable, in `legacy/`).
