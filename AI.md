# AI use

## My part

The idea, the design and the direction were mine. I used AI to write code faster, and spent my time on deciding what the tool should do, checking what it produced and pushing back when it was wrong.

- **The problem.** I study other YouTube channels for my own Shorts and wanted a quick way to see which of their videos actually worked, and to save them for later study and AI training data
- **How it should behave.** I defined the rules: Latest is simply newest first and ignores dates. Popular ranks everything by views, top 10 shows the top 10, and Week / Month / Year narrows that down. Select all with the option to untick single videos. Transcripts, Videos, Audio or Both. One folder per channel, files named with exact view counts
- **Technical choices.** Python and tkinter instead of C++, so the whole thing stays small and readable. When yt-dlp couldn't give exact views or dates for Shorts, I looked into the YouTube Data API, got a key and brought it in, but only for views and dates. Comments, likes and AI summaries weren't needed for what I'm researching, so I left them out
- **Design.** I compared three layouts and picked a dark charcoal one with a single accent colour, and kept the interface plain on purpose
- **Testing as a user.** I ran it on real channels and checked it against what I expected. That's how I caught Long form looking like it did nothing, the date filter staying lit after switching back to Latest, a cut-off folder name and a table with no scrollbar. Each one became a fix

## The tools

- **OpenAI Codex** for a small command-line transcript script this project grew out of (now `youtube_srt.py`) and its first tests
- **Claude Code** as a coding assistant: it wrote most of the window, the new download options and the API code from my instructions, looked up documentation and similar tools for me, and helped turn my notes into these write-ups

## Problems I caught in the AI's work

- The window updated the screen from a background thread, which tkinter doesn't allow. It crashed in testing and had to be rebuilt around a queue (RESEARCH.md #4)
- Every upload date came back blank, because the code assumed the yt-dlp Python library returns dates the same way the terminal does. It returns a timestamp (#5)
- The same video showed different "vs avg" scores depending on the mode, because the average was taken over a different number of videos (#6)
- Using YouTube's own popular-sort link didn't work, yt-dlp ignores it, so I had the sorting done on our side (#2)
- When a channel had no long videos, the old list stayed on screen and made it look broken (#7)

## How I checked it

- Ran it on real channels (Gneef for Shorts, MrBeast for both) and compared titles, order, views and dates with YouTube
- Compared numbers with and without the API: "Stay Sad" went from a rounded 2,000,000 to 2,062,778
- 5 unit tests with a fake yt-dlp (`python -m unittest`)
- Downloaded real files and opened them
- Went through the code function by function so I can explain each part, and made sure the API key never went into Git
