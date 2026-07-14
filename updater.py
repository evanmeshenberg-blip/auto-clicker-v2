"""In-app self-updater for Auto Clicker Pro.

On launch (only when running as the packaged .exe), this checks the GitHub
Releases page for a newer version. If one exists, it asks the user, then
downloads the new .exe and swaps itself in using the standard Windows
"rename the running exe" trick.

Uses only the Python standard library — no extra dependencies.
"""

import json
import os
import subprocess
import sys
import threading
import urllib.request
import tkinter.messagebox as mbox

# ── Where to look for releases ────────────────────────────────────────────────
GITHUB_OWNER = "evanmeshenberg-blip"
GITHUB_REPO  = "auto-clicker-v2"
ASSET_NAME   = "AutoClickerPro.exe"      # must match the built exe name
API_LATEST   = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"

_OLD_SUFFIX = "_old.exe"
_NEW_SUFFIX = "_new.exe"


def _parse_version(v):
    """Turn 'v1.2.3' (or '1.2.3') into a comparable (1, 2, 3) tuple."""
    v = (v or "").strip().lstrip("vV")
    parts = []
    for chunk in v.split("."):
        num = ""
        for ch in chunk:
            if ch.isdigit():
                num += ch
            else:
                break
        parts.append(int(num) if num else 0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def _fetch_latest():
    """Return (tag_name, asset_download_url) for the latest release."""
    req = urllib.request.Request(
        API_LATEST,
        headers={"User-Agent": "AutoClickerPro-Updater",
                 "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=8) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    tag = data.get("tag_name", "")
    url = None
    for asset in data.get("assets", []):
        if asset.get("name") == ASSET_NAME:
            url = asset.get("browser_download_url")
            break
    return tag, url


def _exe_paths():
    exe_path = sys.executable
    folder   = os.path.dirname(exe_path)
    base     = os.path.splitext(os.path.basename(exe_path))[0]
    return (exe_path,
            os.path.join(folder, base + _OLD_SUFFIX),
            os.path.join(folder, base + _NEW_SUFFIX))


def cleanup_old():
    """Remove the leftover *_old.exe from a previous successful update."""
    if not getattr(sys, "frozen", False):
        return
    try:
        _, old_path, _ = _exe_paths()
        if os.path.exists(old_path):
            os.remove(old_path)
    except Exception:
        pass


def _do_update(root, url):
    """Download the new exe, swap it in, relaunch, and exit."""
    exe_path, old_path, new_path = _exe_paths()
    try:
        # 1) download the new exe next to the current one
        req = urllib.request.Request(
            url, headers={"User-Agent": "AutoClickerPro-Updater"})
        with urllib.request.urlopen(req, timeout=120) as resp, \
                open(new_path, "wb") as f:
            f.write(resp.read())

        # 2) clear any stale *_old.exe, then rotate current -> old, new -> current
        if os.path.exists(old_path):
            try: os.remove(old_path)
            except Exception: pass
        os.rename(exe_path, old_path)     # Windows lets you rename a running exe
        os.rename(new_path, exe_path)

        # 3) relaunch the freshly installed exe and quit this one
        subprocess.Popen([exe_path], close_fds=True)
        try:
            root.after(0, root.destroy)
        except Exception:
            pass
        os._exit(0)
    except Exception as e:
        # best-effort rollback so the app still works
        try:
            if not os.path.exists(exe_path) and os.path.exists(old_path):
                os.rename(old_path, exe_path)
            if os.path.exists(new_path):
                os.remove(new_path)
        except Exception:
            pass
        try:
            root.after(0, lambda: mbox.showerror(
                "Update failed", f"Could not complete the update:\n{e}"))
        except Exception:
            pass


def check_for_update(root, current_version):
    """Kick off a background check; prompt the user if a newer version exists.

    No-op unless running as the packaged .exe (so dev runs aren't disturbed).
    """
    if not getattr(sys, "frozen", False):
        return

    def worker():
        try:
            tag, url = _fetch_latest()
        except Exception:
            return   # offline / rate-limited / no releases — fail quietly
        if not tag or not url:
            return
        if _parse_version(tag) <= _parse_version(current_version):
            return   # already up to date

        def prompt():
            if mbox.askyesno(
                    "Update available",
                    f"A new version ({tag}) is available.\n"
                    f"You're running v{current_version}.\n\n"
                    f"Download and install it now?"):
                threading.Thread(
                    target=lambda: _do_update(root, url), daemon=True).start()

        try:
            root.after(0, prompt)
        except Exception:
            pass

    threading.Thread(target=worker, daemon=True).start()
