# Windows app maintenance

Version: `0.1.0-rc1`, retained from the current product.

Source: `apps/windows/src`; shared local services: `core/transcriber/local_services.py`; scraper and owner/profile bridge: `core/instagram-scraper`.

The window closes into the tray. Tray Open restores it; Quit stops workers and child processes. The app registers its own device, heartbeats and polls separate transcription/scan channels concurrently. Existing local identity/code is encrypted in `%LOCALAPPDATA%\OutreachMachine\device.dat`. Never delete it, replace it with a test identity or rotate its code during an update.

Website: https://outreach-tools-blue.vercel.app, set in `apps/windows/src/app_paths.py`. The legacy standalone helper in archive is inactive reference code and still targets the old site.

## Resources and building

Canonical resources stay in `apps/windows/resources`: `ggml-small.en.bin` (487,614,201 bytes), browser/Chromium, media/FFmpeg and yt-dlp, whisper/whisper-cli, icon and licenses.

The frozen app uses its bundled `_internal/resources`. Installed models live in Windows user data. Inno Setup avoids a second installed model copy. The installer includes its own runtime; it needs no development folders or separately installed Python/Node.

Build from master: `& '.\tools\build-windows.ps1'`. This wraps `apps/windows/packaging/build.ps1`, PyInstaller and Inno Setup. Output: `releases/windows/0.1.0-rc1/OutreachMachine-Setup.exe`.

Build prerequisites: installed Python 3.14, Windows SDK/system libraries, retained `.buildenv`, `packaging/requirements-lock.txt`, retained Inno Setup compiler and resources. `.buildenv` can be recreated using Python's venv and the locked requirements; it is not part of the installed runtime. Its pyvenv metadata mentions the old creation path, but the moved interpreter was executed and used for successful builds.

Change the application version consistently in app_paths.py, installer.iss and the versioned release paths for a future functional release. This consolidation deliberately retains the existing release-candidate version.

Updating website UI does not require rebuilding Windows. Editing local processing/shared core does. Worker/API contract changes require testing both sides.

## Isolation test

`tools/test-isolated-installer.ps1` uses a separate temporary installation and disposable identity; it preserves the installed app's uninstall registration/startup value. `tools/test-originals-unavailable.ps1` temporarily hides old source folders, rebuilds, and restores them. Production device/code fingerprints are checked separately with read-only SQL.

Separate-folder tests run on this same Windows account/computer. A clean Windows VM or another computer was not available; do not treat that as tested.
