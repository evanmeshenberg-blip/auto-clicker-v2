# Auto Clicker Pro

A Windows auto-clicker and macro tool with a fresh tabbed interface. High-speed
clicking, full mouse/keyboard macro recording & playback, global hotkeys, and a
cyan-on-slate UI.

> **Platform:** Windows only. The app uses the Windows mouse API (`ctypes.windll`)
> and `winsound`, so it will not run on macOS or Linux. Building/running happens
> on Windows — or in the cloud via GitHub Actions (see below).

## Features

- **High-speed clicker** — configurable interval, left/right/middle button,
  optional ±10 ms jitter, click limit, and an optional extra key per click.
- **Macro engine** — record mouse moves, clicks, scrolls, and keystrokes with a
  3-second countdown, then replay at 0.1×–10× speed, with optional looping.
- **Global hotkeys** — assign any key to toggle the clicker or macro playback.
  `ESC` stops everything; `]` toggles recording.
- **Config persistence** — settings are saved to `config.json` automatically.

## Running from source (on Windows)

```bat
python -m pip install -r requirements.txt
python auto_clicker.py
```

## Building the .exe

### Option A — let GitHub build it for you (recommended)

Every time you push a version tag, GitHub Actions builds the Windows `.exe` on a
Windows cloud runner and attaches it to a **Release**. No local build needed.

```bash
git tag v1.0.0
git push origin v1.0.0
```

Then open the **Releases** page of your repo to download `AutoClickerPro.exe`.
You can also trigger a build manually from the **Actions** tab
("Build Windows EXE" → "Run workflow").

### Option B — build locally (on a Windows machine)

```bat
pip install -r requirements.txt pyinstaller
pyinstaller AutoClicker.spec
```

The executable appears in `dist/AutoClickerPro.exe`.

## Versioning

The app version lives in `__version__` at the top of `auto_clicker.py`. Bump it,
commit, then tag with a matching `vX.Y.Z` to cut a release.

## Credits

Rebuilt layout on top of the original clicker engine.
