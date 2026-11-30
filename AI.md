# How I used AI

I used AI a lot on this project and I want to be clear about where.

## Tools

- **OpenAI Codex**: wrote the first version of `youtube_srt.py`, the command-line tool that saves transcripts and videos, plus its tests and `setup.sh`. That's the first commit in this repo
- **Claude (Claude Code)**: wrote most of the new code (the window in `gui.py`, the audio option, views in file names, the YouTube API part, the filters, the dark theme). It also ran the tests, drove the window to check it worked, and helped me research other tools and the YouTube API
- Claude also helped me draft this README, RESEARCH.md and this file from what actually happened in our sessions. I went through them and changed them to say what I mean

## What I did myself

- Picked the problem (finding the best videos on a channel for my own research and for AI training data)
- Decided the features: Latest vs Popular, Week/Month/Year only for Popular, Select all, Audio and Both options, exact views in the file names
- Made the design calls when there was a choice. For example: Python and tkinter instead of C++ (so I could understand it), only exact views and dates from the API (no comments or likes), no hover effects, the dark charcoal theme
- Tested it by actually using it on real channels and reporting what looked wrong

## Things the AI got wrong or that didn't help

- **The window crashed.** The first window updated the screen from a background thread. tkinter doesn't allow that, and it crashed in testing. It was rewritten to use a queue (see RESEARCH.md #4)
- **Upload dates were blank.** The code assumed the yt-dlp Python library gives the same `upload_date` as the terminal. It doesn't, it gives a timestamp (RESEARCH.md #5)
- **"vs avg" wasn't consistent.** The first version averaged over a different number of videos depending on the mode (RESEARCH.md #6)
- **The suggestion to use YouTube's own popular sort URL didn't work.** yt-dlp ignored it (RESEARCH.md #2)
- **An error left old results on screen.** When Long form failed on a Shorts-only channel the old list stayed up, which made me think long videos were broken (RESEARCH.md #7)
- **It added things I didn't need.** Hover colours on buttons, and code written in a very packed style (several statements on one line). I had the hover effects removed because I'd have to explain code that does nothing useful
- **Sources didn't agree.** When it researched API costs, the sources it found disagreed. I went with the official Google docs

## How I checked the AI's work

- **Ran it on real channels** (Gneef for Shorts, MrBeast for both) and compared what the app showed with the YouTube website: titles, order, views, dates
- **Checked the numbers.** "Stay Sad" showed 2,000,000 views without the API and 2,062,778 with it, which matched YouTube
- **Unit tests:** `python -m unittest` runs 5 tests with a fake yt-dlp (URL handling, transcription to SRT, video download, batch report and ZIP, and the picked audio download with views in the file name). I ran them after every change
- **Downloaded real files** and opened them. For example the MP3 test produced a valid 2 min 59 s MP3
- **Reading the code** function by function so I can explain what each part does, and asking for explanations of the parts I don't get yet
- **Checked the API key never goes into Git** with `git ls-files` before pushing
