# YouTube Shorts to timestamped SRT

## Run on Mac

Open Terminal in this folder and run:

```sh
bash setup.sh
bash run.sh 'https://www.youtube.com/@Gneef' --count 35
```

Or run `bash run.sh` to enter a channel URL and count interactively.

Setup installs yt-dlp with its default dependencies, certifi's certificate bundle, and faster-whisper in a private Python environment. It also installs FFmpeg and Deno using Homebrew if they are missing. Requires Python 3.10+; this version was installed on an Apple Silicon Mac with Python 3.13.

## Modes

- `--mode auto` (default): try existing YouTube captions, then transcribe audio if no SRT was obtained.
- `--mode transcribe`: download audio and always perform local speech recognition.
- `--mode captions`: retrieve existing captions directly with youtube-transcript-api; fall back to yt-dlp if direct access fails. No artificial subtitle delay and no audio transcription. The direct route saves one matching track, preferring uploaded captions. Videos without matching captions are skipped.

The first transcription downloads a Whisper model. Speech recognition runs locally on the CPU, requires no paid API key, and may take a while. Temporary audio is deleted afterwards, including on ordinary failures. The default `base` model favors speed; use `--model small` for a larger, slower model. Model files are cached by the model library for later runs.

## Output

Each run creates a channel-named folder and ZIP in `/Users/yami/roblox animation/compatitor vids n transcript`. Separate SRT files sit directly in that folder and are named after their video titles. Unsupported filename characters are replaced, long titles are shortened, and duplicate titles receive numbered suffixes. Repeated channel runs add a date/time suffix to the folder to preserve earlier results. `report.csv` maps titles and URLs to filenames; `run.json` records the request. Use `--output "/path/to/folder"` to change the parent directory or `--no-zip` for folder only.

The count is videos checked, not guaranteed successful transcriptions. The tool reads the channel's Shorts tab in the order YouTube returns. Use `--kind videos` for regular uploads. Individual video URLs and playlists also work. Private/deleted videos and blocked downloads cannot be transcribed; failures are reported and the batch continues. YouTube rate limits still apply.

## Language and timing

`--speech-language en` sets the spoken language for Whisper; by default it auto-detects. `--language 'en.*'` selects YouTube caption tracks only. Whisper transcribes the spoken language rather than translating. SRT cues use segment timestamps; automatic recognition can make mistakes, especially with music or overlapping voices. No detected speech is reported as `no_speech`.

## Troubleshooting

Rerun `bash setup.sh` to update dependencies. The certificate fix installs certifi and enables its trusted certificate bundle; TLS verification stays enabled. If YouTube requires your login, `--cookies-from-browser chrome` is available explicitly, but cookies are not read by default. Rate limits should be allowed to clear before retrying.

Listing/download operations time out after four minutes each; model download and transcription can take longer. Ctrl-C during processing saves completed results. Rerunning creates a fresh batch, not a resumed one. Exit 0 means at least one SRT exists; 2 means no SRT exists; 1 indicates a setup/listing error. Always check the CSV for partial failures.

## Projects used and alternatives checked

- yt-dlp: https://github.com/yt-dlp/yt-dlp — channel discovery and media/caption retrieval.
- faster-whisper: https://github.com/SYSTRAN/faster-whisper — local speech recognition with segment timestamps.
- yt-whisper: https://github.com/m1guelpf/yt-whisper — existing yt-dlp + Whisper CLI; documented output is VTT.
- youtube-transcript-api: https://github.com/jdepoix/youtube-transcript-api — existing caption retrieval and SRT formatting; does not create speech recognition captions when none exist.

Run local tests with `python3 -m unittest discover -s . -p 'test_*.py' -v`.


## Separate video and transcript commands

```sh
bash transcripts.sh '@Gneef' --count 35
bash videos.sh '@Gneef' --count 10
```

These commands save separate `Channel - Transcripts` and `Channel - Videos` folders in your configured destination. Video mode downloads MP4 files named after video titles, without captions or speech recognition. Transcript mode keeps its fast captions-first behavior with speech fallback. Each supports its own count, channel URL, and `--kind videos` for regular uploads instead of Shorts. Videos include sound when available. Video downloads may use substantial disk space; `--no-zip` avoids duplicating them in a ZIP. Missing titles use the video ID. Duplicate names get numbered suffixes. Existing folders get a timestamp suffix on subsequent runs.
