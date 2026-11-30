#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if ! command -v python3 >/dev/null; then
  echo 'Install Python 3 from https://www.python.org/downloads/macos/ then rerun this script.'
  exit 1
fi
if ! command -v ffmpeg >/dev/null; then
  if command -v brew >/dev/null; then
    brew install ffmpeg
  else
    echo 'Install Homebrew from https://brew.sh, then run: brew install ffmpeg'
    exit 1
  fi
fi
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade "yt-dlp[default]" certifi youtube-transcript-api faster-whisper "av>=11,<19"
if ! command -v deno >/dev/null; then
  if command -v brew >/dev/null; then
    brew install deno
  else
    echo "For full YouTube support install Deno: https://deno.com/"
  fi
fi
echo 'Ready. Run: .venv/bin/python gui.py  (or double-click "YouTube Research.command")'
