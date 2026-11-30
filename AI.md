# AI use

## My part

I chose the problem and drove the project. Concretely:

- **Requirements.** Latest vs Popular, Week / Month / Year only applying to Popular, Select all, Transcripts / Videos / Audio / Both, one folder per channel, file names with exact view counts
- **Technical decisions.** Python and tkinter instead of C++ so the whole thing stays small enough for me to understand. Bringing in the YouTube Data API once it was clear yt-dlp couldn't give exact views or Shorts dates, and only asking it for views and dates (no comments or likes). Plain `urllib` instead of Google's client library
- **Keeping it simple.** I cut things that added code without adding value: hover effects, comments, likes, AI summaries
- **Testing by using it.** Most of the real bugs came from me running it on real channels and noticing something was off: Long form looking like it did nothing, the date filter "sticking" after switching back to Latest, a cut-off folder name, no scrollbar on the table

## The tools

- **OpenAI Codex** for the first command-line version of `youtube_srt.py` and its tests
- **Claude Code** as a coding assistant for the window, the new download options and the API code, for looking up docs and other tools, and for help writing up these documents

## Where the AI was wrong

- The first window updated the screen from a background thread, which tkinter doesn't allow. It crashed in testing and was changed to use a queue (RESEARCH.md #4)
- It assumed the yt-dlp Python library returns `upload_date` like the terminal does. It returns a timestamp, so every date was blank (#5)
- "vs avg" was averaged over a different number of videos depending on the mode, so the same video showed different scores (#6)
- Its suggestion to use YouTube's own popular-sort URL didn't work, yt-dlp ignores it (#2)
- When listing failed, the old results stayed on screen, which hid the real reason (#7)
- It tended to write packed code (several statements on one line) and add visual extras I hadn't asked for

## How I checked it

- Ran it on real channels (Gneef for Shorts, MrBeast for both Shorts and long videos) and checked titles, order, views and dates against YouTube
- Compared numbers with and without the API: "Stay Sad" went from a rounded 2,000,000 to 2,062,778
- 5 unit tests with a fake yt-dlp, run after changes (`python -m unittest`)
- Downloaded real files and opened them
- Went through the code function by function until I could explain each part, and checked that the API key never went into Git
