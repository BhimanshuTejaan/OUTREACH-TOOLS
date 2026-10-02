# Change log

## 2026-10-02 — consolidation of existing 0.1.0-rc1

- Preserve current Vercel/GitHub website history and byte-identical UI/API source in apps/website.
- Move Windows packaging/source/resources into apps/windows.
- Move existing processing modules into core; add development/PyInstaller search paths only.
- Move installer output to releases/windows/0.1.0-rc1; preserve installed model/data paths.
- Preserve old standalone/Sites source and history locally in archive; hold generated/duplicate files for test-gated cleanup.
- Add inventory, dependency, deployment, user and testing documentation.
- macOS remains documentation only. No processing, reporting, extraction or UI feature changes.
