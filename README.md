# T-Engine: private browser + SearXNG (college project)

T-Engine is a privacy-focused browser (PyQt6 / Chromium) with a self-hosted SearXNG meta-search engine.
Everything is free and runs on your own PC.

## Setup
1. Install Python 3.10+ and Docker Desktop (free for students).
2. Edit `searxng/settings.yml` and change `secret_key`.
3. `pip install -r requirements.txt`
4. (Optional) `python update_blocklist.py` for a ~80k-domain tracker/ad blocklist.
5. `python browser.py`  - it starts SearXNG automatically (or run `docker compose up -d` yourself).

Upgrading from an earlier version: also set `instance_name: "T-Engine"` in `searxng/settings.yml`.

## Privacy features
- SearXNG on localhost (127.0.0.1 only): no accounts, no tracking, queries sent via POST, images proxied
- Off-the-record profile: no history, cache, or cookies saved to disk
- Third-party cookies blocked
- Ad/tracker blocking by domain list (blocklist.txt)
- HTTP -> HTTPS upgrade (toggle `HTTPS_ONLY` in browser.py)
- Generic user agent, WebRTC local-IP leak disabled, plugins off
- Camera / mic / location / notification requests auto-denied
- Live "blocked requests" counter

## Appearance (palette button, top-right)
- Upload your own wallpaper for the new-tab page
- Pick any theme color: logo, tabs, links and buttons follow it, also on the search pages
- Light mode, dark mode, or follow the system setting
- Only these three choices are saved (in `%APPDATA%\\T-Engine`); history and cookies never are

## Shortcuts
Ctrl+T new tab, Ctrl+W close tab, Ctrl+L focus address bar, F5 reload

## Limitations (mention in your report)
- Upstream search engines still see your PC's IP (use a VPN/Tor for more)
- Domain blocking is weaker than uBlock-style cosmetic filtering
- Fingerprinting is reduced, not eliminated
- Based on Chromium, so it is not a from-scratch rendering engine
