"""Render an anonymous public calendar with a real Chromium browser.

Some booking systems are JavaScript applications or deny non-browser HTTP
clients, while still exposing their availability grid to anonymous visitors.
This helper deliberately starts Chromium with a fresh temporary profile and
only reads rendered calendar availability.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def executable() -> str:
    """Return the Chromium binary configured for the current runner."""
    configured = os.environ.get("PADEL_CHROME")
    candidates = [configured] if configured else []
    candidates += [
        shutil.which(name)
        for name in ("chrome", "google-chrome", "google-chrome-stable", "chromium", "chromium-browser")
    ]
    # Useful for local macOS runs; GitHub Actions supplies PADEL_CHROME.
    candidates.append("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    for candidate in candidates:
        if candidate and Path(candidate).is_file() and os.access(candidate, os.X_OK):
            return candidate
    raise RuntimeError(
        "Chromium was not found; set PADEL_CHROME to its executable path "
        "(the GitHub Actions workflow does this automatically)"
    )


def render(url: str, *, wait_ms: int = 5000) -> str:
    """Return the DOM after an anonymous page load and its client-side rendering."""
    with tempfile.TemporaryDirectory(prefix="padel-chromium-") as profile:
        result = subprocess.run(
            [
                executable(),
                "--headless=new",
                "--disable-gpu",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-background-networking",
                "--disable-component-update",
                "--disable-sync",
                f"--user-data-dir={profile}",
                f"--virtual-time-budget={wait_ms}",
                "--dump-dom",
                url,
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
    if result.returncode or not result.stdout.strip():
        detail = result.stderr.strip().replace("\n", " ")[-500:]
        raise RuntimeError(f"Chromium could not render {url}: {detail or 'no DOM returned'}")
    return result.stdout
