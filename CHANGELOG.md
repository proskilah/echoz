# Changelog

## 8.5.1
- **Smaller volume bar**: "Normal" is now 25% smaller, there's a new "Small" size, and "Large" is the old "Normal".
- The bar shrinks on smaller screens and lower game resolutions, so it no longer looks huge in a stretched 4:3 game.

## 8.5.0
- **Your volumes always come back.** Windows remembers each app's volume, so if the PC was shut down, or the app
  closed, while ducking had your music lowered, it stayed low the next time (and kept getting lower). The same
  happened with apps left muted by focus mode. Echoz now remembers what it changed and undoes it as soon as the app
  is back. Changes you make yourself in the meantime are respected.
- **Volume keys while ducking** now move *your* volume in normal steps (before, one press could jump about 15%), and
  the bar and the mixer show your volume instead of the temporarily lowered one.
- Games detected with a bare process name show their real name (e.g. "Counter-Strike 2" instead of "Cs2").

## 8.4.1
- **Typing detection no longer flickers**: once Echoz notices you're typing, the volume bar stays hidden until you
  stop (about 2.5 seconds), whatever letters you press. Escape or going back to moving in your game ends it.
- The bar no longer flashes on the first letter of a message, and disappears if it was already on screen when you
  start typing. Volume keys also change the volume without showing the bar while you type.

## 8.4.0
- **New logo**: a slanted "E" whose three bars are like mixer levels, with the middle one in neon cyan — cleaner and
  easier to recognise in the taskbar and tray, still with a gaming feel.
- **Smart typing mode** (replaces "hide the bar while typing", same switch): while you type, arrows, Delete, Home,
  End… bound without Ctrl/Alt are left to your text instead of skipping songs or toggling focus mode. Toggle
  (Insert) always works.
- **Automatic updates wait for a pause**: Echoz installs an update only after a minute without key presses, so it
  never restarts in the middle of a match.
- Fixed: "Task was destroyed but it is pending!" errors in the log when closing Echoz.
- Fixed: the `.exe` properties showed version 8.1.0; the file version now always matches the app.
- Windows components (TextInputHost…) no longer appear in "Seen before", and apps with a generic description
  ("Microsoft® Windows® Operating System") show their real name. Popular games pinned by name show a proper name
  (e.g. "Counter-Strike 2" instead of "cs2").

## 8.3.2
- Fixed: after an automatic update, the new version failed to start with "Failed to load Python DLL … _MEIxxxx
  \python312.dll". It inherited PyInstaller variables pointing to the old version's (already deleted) temporary
  folder. The new `Echoz.exe` is now started with a clean environment. CI now checks this with the real compiled
  `.exe`.

## 8.3.1
- Fixed: the **Check now** button in Settings → Updates did nothing (since 8.1). The updater was attached to the
  window after the Settings page had been built, so the button stayed disabled. Automatic update checks were not
  affected.

## 8.3.0
- **Hide the volume bar while typing** (on by default, Display page): if you press an app's key in the middle of a
  message, Echoz still switches to that app but doesn't show the bar. Typing is told apart from game movement
  (W A S D, space…), key repeat and Ctrl/Alt shortcuts; a text cursor in the active window makes detection faster.
- New project website: https://proskilah.github.io/echoz/

## 8.2.0
- **Scenes**: save the current volume of every app as a named scene and apply it with a hotkey, from the tray
  or from the new *Scenes* page. Apps that are closed when you apply a scene get their volume as soon as they open
  (for 30 minutes). Scenes can be updated, renamed, reordered, and apps can be removed from them.
- **Microphone mute hotkey**: mutes the default microphone(s) system-wide, even while Echoz is paused. On-screen
  notification (also when the mic is muted from outside Echoz, e.g. a headset button), a red badge on the tray
  icon and a "Mic muted" pill in the app — click it to unmute.
- **Auto-enable with games**: pick apps (from Settings or each app's menu in the mixer) that turn Echoz on when
  they start playing audio and pause it when they close. A manual toggle always wins.
- **Backup**: export and import all settings to a file (Settings → Backup).
- On first run, Echoz now uses the **Windows display language** (English unless Windows is in Spanish).
- Middle-click the tray icon to enable/pause control.
- Key names follow the interface language (Del / Supr, PgUp / RePág).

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
