# Canonical local transcriber

`local_services.py` is the same working transcription/service implementation used by the Windows app. Downloads with bundled yt-dlp, extracts audio with bundled FFmpeg and transcribes with whisper-cli and ggml-small.en.bin. The full transcript is retained. Its scan method calls the canonical website bridge.

Windows resource and app-data paths come from `apps/windows/src/app_paths.py`. These adapters remain Windows-specific; this is not yet a standalone Mac runtime. Rebuild the Windows installer after editing this module.
