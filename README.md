# OnionAggregate

Privacy-focused desktop PyQt6 `.onion` search aggregator modeled after [Ghost / digital-spyglass-android](https://codeberg.org/sookoothaii/digital-spyglass-android).

## Features
- **All 13 Ghost `.onion` Search Engines**: Ahmia, Torch, TorDex, Tor66, OnionLand, Excavator, Amnesia, TheDeepSearches, Torland, Onionway, OSS, Not Evil, and Torgle.
- **Runtime Tor Download**: Automatically detects the user's OS and CPU architecture (`windows-x86_64`, `windows-i686`, `linux-x86_64`, `linux-i686`, `linux-aarch64`, `macos-x86_64`, `macos-aarch64`) and downloads the official Tor Expert Bundle from `dist.torproject.org` at runtime if missing.
- **Isolated Tor Lifecycle**:
  - Starts Tor **only** when the app launches, and shuts it down cleanly on exit.
  - Binds to a free **non-default** localhost SOCKS5 port (`19450–19550`) so it never conflicts with a system-level Tor (`9050`) or Tor Browser (`9150`).
  - Runs with `--AvoidDiskWrites 1` and an ephemeral temporary `--DataDirectory` wiped on exit.
- **Privacy-First**:
  - Strict `.onion`-only egress (zero clearnet fallback).
  - Per-engine SOCKS5 auth credentials for `IsolateSOCKSAuth` circuit isolation.
  - RAM-only operation: searches, results, and statuses are never written to disk, with a **Panic Wipe** (`Ctrl+Shift+W`) button.
  - Okapi BM25 + multi-engine agreement ranking and scam/mirror flagging.
- **Two Bundled PyInstaller PyQt6 Apps**:
  1. `OnionAggregate` — the main search application.
  2. `OnionAggregate-Setup` — the PyQt6 Installer / Updater / Uninstaller (embeds `OnionAggregate` as its payload).

## Development & Build

```powershell
# Activate virtual environment
.venv\Scripts\Activate.ps1

# Run unit tests
pytest -v

# Run main app from source
python -m onion_aggregate.app.main

# Build both PyInstaller executables into dist/
python build.py
```
