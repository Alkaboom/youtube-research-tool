# YouTube Research Tool

[![tests](https://github.com/Alkaboom/youtube-research-tool/actions/workflows/tests.yml/badge.svg)](https://github.com/Alkaboom/youtube-research-tool/actions/workflows/tests.yml)

A small desktop app for finding the videos that actually worked on a YouTube channel, and saving them so I can study them later.

You type a channel, it shows you a table of that channel's videos with views, upload date and how each one did compared with the channel's normal. You tick the ones you care about and download them as transcripts, videos, MP3 audio, or transcripts and video together.

## Screenshots

**Gneef's most popular Shorts from the last month**, three of them ticked to download as videos:

![Popular Shorts this month](screenshots/popular-this-month-shorts.jpg)

**MrBeast's most popular long videos from the last year:**

![Popular long-form videos this year](screenshots/popular-this-year-long-form.jpg)

**After clicking Download ticked**, the transcript is saved into a `MrBeast - Transcripts` folder:

![Download finished](screenshots/download-finished.jpg)

## Why I built it

I make story videos for YouTube Shorts. When I study other channels I want to know which of their videos really took off, not just which ones are newest. YouTube's own channel page doesn't make that easy, and copying titles and view counts into a spreadsheet by hand takes forever.

I'm also collecting examples to train an AI model on what a good video looks like (pacing, hooks, that kind of thing). For that I need the video, the transcript and the numbers together, in a tidy folder, for a lot of videos at once.

So the problem was: **given a channel, show me its best videos and let me save them in bulk.**

## What it does

- **Input:** a channel link or @handle (for example `@MrBeast`), plus a few choices
- **Shorts or Long form:** which tab of the channel to look at
- **Latest or Popular:** newest first, or most viewed first
- **Week / Month / Year / All:** only used with Popular. "Popular this month" means the most viewed videos uploaded in the last 30 days
- **How many:** 20, 40, whatever you want
- **The table** shows title, exact views, upload date and **vs avg** (that video's views divided by the channel's average)
  - blue = 3x the average or more (a hit, worth studying)
  - white = normal
  - grey = under half the average
- **Select all** or tick single rows, then **Download ticked** as Transcripts, Videos, Audio or Both
- **Export CSV** saves the table as a spreadsheet

Output goes into one folder per channel, like `Gneef - Videos/`, and the files are named after the video and its views, for example `Stay Sad - 2,062,778 views.mp4`. Each download folder also gets a `report.csv` saying which videos worked and which didn't (and why).

## How to run it

You need a Mac with Python 3.10 or newer and [Homebrew](https://brew.sh).

```bash
git clone <this repo>
cd <this repo>
bash setup.sh
.venv/bin/python gui.py
```

`setup.sh` makes a private Python environment (`.venv`) and installs yt-dlp, faster-whisper and the other libraries. It also installs ffmpeg with Homebrew if it's missing. After that you can just double-click `YouTube Research.command`.

If your Python came from Homebrew and the window doesn't open, you may need `brew install python-tk`. The Python from python.org already includes it.

### Optional: YouTube API key (recommended)

Without a key the app still works, but views on Shorts are rounded ("2M") and Shorts have no upload dates, so Week/Month/Year can't filter them.

With a key you get exact views and real upload dates for everything:

1. Go to [console.cloud.google.com](https://console.cloud.google.com), make a project and enable **YouTube Data API v3**
2. Credentials → Create credentials → API key. Restrict it to the YouTube Data API
3. Save the key in a file called `youtube_api_key.txt` next to `gui.py`

The key file is in `.gitignore` so it never ends up on GitHub. Each search uses about 6 of the free 10,000 daily units.

### Command line

The downloader also works on its own without the window:

```bash
.venv/bin/python youtube_srt.py @Gneef --count 20 --download transcripts
.venv/bin/python youtube_srt.py @MrBeast --kind videos --download audio --count 5
.venv/bin/python youtube_srt.py --help
```

### Tests

```bash
.venv/bin/python -m unittest -v
```

The tests use a fake yt-dlp so they run offline in a couple of seconds.

They also run automatically on GitHub on every push (`.github/workflows/tests.yml`), on a fresh machine with the exact versions in `requirements.txt`. The badge at the top shows whether the latest version passes.

## How it works

There are two Python files.

**`youtube_srt.py`** (about 270 lines) is the downloader. It started as a command-line tool and the window just calls it.

1. Turns whatever you typed into the right channel page (`/shorts` or `/videos`)
2. Asks [yt-dlp](https://github.com/yt-dlp/yt-dlp) for the list of videos, or reads a list the window already picked (`--picked`)
3. For each video:
   - transcripts: tries the video's existing captions first. If there are none it downloads only the audio and transcribes it on my own computer with faster-whisper, then deletes the audio
   - videos / audio: downloads with yt-dlp and renames the file to `Title - views`
4. Writes `report.csv`, `run.json` and a ZIP of the folder

**`gui.py`** (about 240 lines) is the window, built with tkinter, which comes with Python.

1. **Listing:** yt-dlp gets the 300 newest uploads of the channel (just the list, nothing is downloaded). If there's an API key, the YouTube Data API is asked for exact views and upload dates, 50 videos per request
2. **Sorting and filtering:** done in Python on that saved list. That's why clicking Popular or Month is instant. **Refresh** throws the saved list away and asks YouTube again
3. **vs avg:** each video's views divided by the average views of those 300 uploads
4. **Downloading:** the ticked videos are written to a small JSON file and passed to `youtube_srt.py --picked`, once per type (twice for "Both")
5. **Not freezing:** fetching a list and downloading take seconds to minutes, so they run in background threads. tkinter can only be touched from its own thread, so the threads put their results in a queue and a small function (`poll`) checks that queue every 200 ms and updates the window

## Limitations

- **Popular is my ranking, not YouTube's.** YouTube's own "Popular" sort isn't reachable through yt-dlp, so I take the 300 newest uploads and sort them by views. For a channel that posts several times a day, 300 uploads might only go back a few weeks, so "Popular this year" really means "popular among the last 300"
- Without an API key, Shorts views are rounded and Shorts have no dates
- Mac only for now (the launcher, the setup script and the default folder are Mac-style)
- Download speed depends on YouTube. If YouTube rate-limits you, the failed videos are listed in `report.csv`

## What I'd improve with more time

- Use the API's search to look across **many channels** for a topic, not just one channel
- Scan more than 300 uploads, or keep paging until the date filter is covered
- Pacing numbers from the transcripts (words per second, how fast the first 3 seconds go) and cuts per second from the video, to feed into the AI training data
- Retention data for my own channel through the YouTube Analytics API (where viewers drop off), which is the best "good / bad" label I could get
- Make it run on Windows too
- Tests for the window's sorting and filtering code (right now only the downloader has tests)

## A note on use

This is for personal research. Downloading other people's videos can go against YouTube's Terms of Service and their copyright, so I only keep the files for my own study and don't re-upload anything. Training on other creators' content is something I'd want proper permission for before doing it at scale.

## Files

| File | What it is |
|---|---|
| `gui.py` | the window |
| `youtube_srt.py` | the downloader (also works from the command line) |
| `test_youtube_srt.py` | unit tests |
| `setup.sh` | one-time install |
| `YouTube Research.command` | double-click launcher |
| `RESEARCH.md` | what I had to learn and what went wrong |
| `AI.md` | how I used AI on this project |
