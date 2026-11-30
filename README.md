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

I make a lot of different content: UGC, animation, story videos, Roblox animation, product reviews. You can't just make a video and hope it works. It has to follow what's working right now, and the only real way to know that is to study the channels that are already winning.

There's a catch though. A big channel getting lots of views doesn't tell you much. It might just have a huge following, or it got there first, or it's the "meta" of that niche. The videos worth studying are the ones doing far better than that channel usually does, especially on smaller channels. And one script on its own teaches you nothing. You need dozens, side by side, to see what overlaps: the hooks, the pacing, how the story moves.

Getting that data by hand was the problem:

- Most transcript sites only do **one video at a time**. Ten or twenty videos means sitting there clicking and waiting
- **Some videos don't have transcripts at all**, so they just get skipped
- Channels post new videos constantly, so you're always behind
- Trends move fast. If I spend hours collecting and comparing scripts, someone else gets there first

I'd also used paid tools like vidIQ. They help, but they're subscriptions, they're full of things I don't need, and the simple thing I actually wanted (give me the best videos from this channel and let me grab their scripts in bulk) isn't really there.

So I built my own. You pick a channel, see which videos really outperformed, tick the ones you want, and leave it running. If a video has captions it uses them, and if it doesn't, it transcribes the audio itself with Whisper on my own computer, so no video gets ignored and nothing is paid. Come back later and the whole data set is sitting in a folder: transcripts, videos or audio, whatever I picked.

The tool only **collects** the data. I use other AI tools afterwards to study the scripts: not to copy them, but to understand why they blew up (pacing, structure, how they market something). I picked this for the challenge because it's a problem I run into all the time and it was clearly solvable, and it's something I'll keep using every day.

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
git clone https://github.com/Alkaboom/youtube-research-tool.git
cd youtube-research-tool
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

## The hardest parts

Full details are in [RESEARCH.md](RESEARCH.md), but these took the most attempts:

- **Getting a transcript for every video, even the ones without one.** It has to work in three layers: first ask YouTube for the video's caption track directly (fast, nothing downloaded), then try again through yt-dlp if that's blocked, and only if there are truly no captions, download just the audio and transcribe it locally with Whisper. Whisper also tends to "hear" words in music or silence, so it needed a voice-detection filter to skip those parts
- **Getting real numbers for Shorts.** It took three tries. yt-dlp's date option worked in the terminal but gave nothing for Shorts, and the views were rounded ("2M"). Moving to yt-dlp's Python library made every date blank, because it returns a timestamp instead. In the end I brought in the official YouTube Data API for exact views and dates, and kept yt-dlp for the listing because it's free and doesn't use up the API quota
- **"Popular" this week / month / year.** YouTube's own popular sort can't be reached this way, so I had to build my own ranking. Then the "vs avg" score came out different depending on which button you clicked first, until the average was always taken over the same 300 uploads
- **Keeping the window responsive.** Downloads take minutes. The first version froze, then crashed with a thread error, and only worked once all the slow work moved to the background and the results came back through a queue

## What I'm proud of

- **No video gets skipped.** If there are no captions, Whisper transcribes the audio locally. That was the thing that annoyed me most about other tools
- **I can leave it running.** Pick 20, 40 or 100 videos, click download, come back later to a full data set. What used to be hours of clicking is now a few minutes of setup
- **It shows what actually worked,** not just what's newest. The "vs avg" score separates real outliers from videos that only did well because the channel is big
- **Select and unselect.** If a video isn't relevant I just untick it, or Select all and remove a few
- **It's free and it's mine.** It does the few things I need, without a subscription

## Limitations

- **Popular is my ranking, not YouTube's.** YouTube's own "Popular" sort isn't reachable through yt-dlp, so I take the 300 newest uploads and sort them by views. For a channel that posts several times a day, 300 uploads might only go back a few weeks, so "Popular this year" really means "popular among the last 300"
- Without an API key, Shorts views are rounded and Shorts have no dates
- Built and tested on macOS (the launcher, the setup script and the default folder are Mac-style)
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
