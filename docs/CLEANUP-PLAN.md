# Cleanup plan — created before moves/deletion

See AUDIT-INVENTORY.md for all measured folder/file sizes and exact large-file hashes.

## Keep

- Current website source/history, lockfile and local private environment file (ignored).
- Windows source, packaging scripts, `.buildenv` (161,117,570 bytes), Inno Setup compiler/tools.
- Canonical Windows `resources` (1,151,756,845 bytes). Keep model, Chromium, FFmpeg, Whisper, icon and licenses. No resource removal based only on duplication.
- Current installer and release documents (820,224,591 bytes); retain the old installer in review until the new one passes.
- Useful standalone test/source/audit documents and old Sites Git history, archived locally.

## Hold as safe-delete candidates; remove only after tests

- Old Sites node_modules: 811,951,302 bytes. Its package-lock/source/history survive; inactive dependencies are reproducible.
- Standalone scraper build: 204,105,247 bytes; dist: 185,991,390 bytes. Superseded by integrated Windows product; source/config survive.
- Duplicate standalone model: 487,614,201 bytes, exact SHA256 match with canonical resource model.
- Windows build/dist: dist 1,470,804,344 bytes plus intermediate output. Must first prove rebuilding from retained resource/source paths.
- Current website .next/test scratch can be rebuilt. Keep current node_modules for convenient development; do not remove active tool dependencies.
- Python bytecode and generated caches; evaluate separately from private/saved data.

## Needs review / never erase in this task without proof

- Legacy worker credentials, private snapshots, saved device identities, browser cookies and session data. Ignore from Git; no values printed.
- Historical debug/scanning captures whose maintenance value is uncertain. Keep in ignored archive.
- Original scattered folders OUTSIDE master: preserve. Temporarily rename/restore only for a controlled isolation test.

No multi-gigabyte backup copy is created. Moves stay inside the master and source hashes plus Git safety tag provide the audit trail.
