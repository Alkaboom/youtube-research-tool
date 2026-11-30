# Research log

Things I didn't know when I started, how I found out, and what went wrong along the way. Roughly in the order it happened.

The goal was simple: collect scripts from the videos that actually performed on a channel, in bulk, including the ones with no transcript, so I'd have enough data to study what makes a video work. Most of the problems below came from YouTube not handing that data over easily.

## 1. Getting a channel's videos without downloading them

**What I needed:** a list of a channel's videos with titles and views, fast, without downloading anything.

**Where I looked:** the yt-dlp README and its `--help`. I'd used yt-dlp before to download single videos, but not for listing.

**What I learned:**
- `--flat-playlist` lists a channel without opening every video, so 300 videos come back in a few seconds instead of minutes
- A channel has separate tabs. `youtube.com/@name/shorts` and `youtube.com/@name/videos` are different lists, which is how the Shorts / Long form switch works
- yt-dlp can be used as a Python library (`yt_dlp.YoutubeDL(...).extract_info(...)`), not only from the terminal

## 1b. Getting a transcript for videos that don't have one

**What I needed:** a script for every video, not just the ones with captions, otherwise my data has holes in it.

**What I learned about YouTube captions:**
- A video can have **creator-uploaded captions** (written by the channel, usually accurate) and/or **auto-generated captions** (YouTube's own speech recognition)
- Some videos have **neither**: very new uploads YouTube hasn't processed yet, videos where the creator turned captions off, or videos that are mostly music
- The library `youtube-transcript-api` asks YouTube's caption service for a video's caption tracks directly, without downloading the video. yt-dlp can do the same with `--write-subs --write-auto-subs --skip-download`

**What I did, in order for each video:**
1. Ask `youtube-transcript-api` for an English track, **preferring the creator's captions over auto-generated ones**, and save it as `.srt`
2. If that request fails, try yt-dlp's caption download instead
3. If there are still no captions, download **only the audio**, run it through **Whisper** on my own computer, write the `.srt` from Whisper's timed segments, then delete the audio

**What I learned about Whisper:** it's OpenAI's open-source speech-to-text model. I use `faster-whisper`, a faster version that runs on a normal laptop CPU. It doesn't need the internet or an account once the model is downloaded (the small `base` model is about 150 MB). It returns the text in segments with start and end times, which map straight onto SRT subtitle lines. Two settings mattered:
- `vad_filter=True`: voice activity detection skips the parts with no speech. Without it Whisper can make up words over music or silence
- `beam_size=5`: it compares 5 candidate transcriptions and keeps the most likely one, slower but more accurate

The `report.csv` says which route each video took (`ok` for captions, `transcribed` for Whisper, `no_speech` if there was nothing to transcribe).

## 2. "Popular" isn't something I can just ask for

I wanted Latest and Popular like on YouTube's channel page.

**What I tried:** adding YouTube's own sort option to the URL (`/videos?view=0&sort=p`). yt-dlp ignored it and I still got newest first. I tested it on MrBeast's channel and compared the order with the website.

**What I did instead:** take the 300 newest uploads and sort them by views myself. Week / Month / Year just filter that list by upload date before sorting.

**The trade-off:** it's not YouTube's real all-time ranking. For a channel that posts a lot, 300 uploads only go back a few weeks. I wrote this down in the README instead of hiding it.

## 3. Shorts had no dates and rounded views

**Problem:** for long videos yt-dlp could give approximate upload dates (with `--extractor-args youtubetab:approximate_date`), but for Shorts the date was always empty. And Shorts views were rounded, "2M" instead of 2,062,778. That made "Popular this week" impossible for Shorts, which is what I care about most.

**Where I looked:** the yt-dlp docs first, then the official YouTube Data API v3 docs (`videos.list` and `search.list` reference pages, and the quota page).

**What I learned:**
- The YouTube Data API is free with a key, with 10,000 "units" a day
- `videos.list` costs 1 unit and can take **50 video IDs at once**, and returns exact `viewCount` and `publishedAt`. So 300 videos = 6 requests = 6 units
- `search.list` is much more expensive, so I only use `videos.list`
- Different sources disagreed on what `search.list` costs (some said 1 unit in its own bucket, older ones said 100). I didn't need it in the end, but it taught me to check the official page and its date, not blog posts

**What I did:** yt-dlp still gets the list (it's free and doesn't touch the quota), then the API fills in exact views and dates. If there's no key, or the API fails, the app keeps the rounded numbers and says so on screen instead of crashing.

**Decision:** Google has an official Python library for this API, but it's a big dependency for one request. I used `urllib` from Python's standard library instead. It's a few lines and easier to explain.

**Keeping the key safe:** the key lives in `youtube_api_key.txt`, which is in `.gitignore`, and the file is only readable by my user. The key should also be restricted in Google Cloud so it only works for the YouTube Data API (the README says how).

## 4. The window froze, then crashed

**Problem:** the first version of the window ran the download and updated the text box from a background thread. My test crashed with:

```
RuntimeError: main thread is not in main loop
```

**Where I looked:** the error message itself, then the Python `tkinter` and `queue` docs.

**What I learned:** tkinter is not thread-safe. Only the main thread should touch the window. The usual pattern is: background threads put results into a `queue.Queue`, and the main thread checks that queue on a timer with `root.after(...)`.

**What I did:** all slow work (listing a channel, downloading) runs in threads that only put messages in a queue. `poll()` runs every 200 ms in the main thread and is the only place that updates the window.

## 5. Upload dates disappeared when I moved to the Python library

**Problem:** from the terminal, yt-dlp printed upload dates for long videos. From Python, the same option gave me `upload_date = None` for every video.

**How I found it:** I printed the raw entries in Python and saw a `timestamp` field (seconds since 1970) where the terminal had shown a date. The terminal version converts it for you, the library doesn't.

**What I did:** a small `day()` function that uses `upload_date` if it's there and otherwise converts `timestamp`.

## 6. "vs avg" changed depending on what I clicked first

**Problem:** the same video showed 0.8x in one view and 0.6x in another.

**Cause:** "Latest 20" only fetched 20 videos, so the average was over 20. "Popular" fetched 300, so the average was over 300. Same video, different average.

**Fix:** always fetch the 300 newest, so the average means the same thing everywhere. It costs about 3 seconds per search, but every click after that is instant because sorting happens on the saved list.

## 7. Long form looked like it did nothing

**Problem:** when I switched from Shorts to Long form, the list didn't change. I thought long videos weren't being included.

**Cause:** the channel I was testing with (Gneef) only posts Shorts. YouTube answered "This channel does not have a videos tab", the app logged the error, and **the old Shorts list stayed on screen**, so it looked like nothing happened.

**How I checked:** I tried a channel that has both (MrBeast). Shorts and Long form gave completely different lists, so the feature worked. The bug was in how errors were shown.

**Fix:** when listing fails, the table is cleared and it says "This channel has no long-form videos."

## 8. Things I noticed while testing

- Between two refreshes, MrBeast's newest video changed its title from "$250,000 Hunger Games In Real Life" to "Last Person Standing Wins $250,000". That's YouTube's title A/B testing. It's a good reason the Refresh button exists
- The API's upload dates were a day off from yt-dlp's approximate ones (14 Nov vs 15 Nov). The API is the real one

## 9. What other tools do

Before adding features I looked at what paid YouTube research tools offer (vidIQ, ViewStats, 1of10, OutlierKit, TubeBuddy). Most of what I read was the companies' own pages or comparisons written by competitors, so I treated feature claims with some caution.

The idea they all share is an **outlier score**: a video's views compared with that channel's usual views. A video with 1M views is a hit on a small channel and a flop on a huge one. That's where my "vs avg" column and the blue / grey colours come from.

I decided not to add comments, likes, AI summaries or title tracking. They were either not needed for what I'm doing or would need a server running all the time.

## 10. Making the window dark

tkinter's default look on Mac ignores most colour settings. I learned that the built-in `clam` theme accepts custom colours, so the whole theme is set in one block at the top of `gui.py`.

## Sources I used

- yt-dlp README and options: https://github.com/yt-dlp/yt-dlp
- YouTube Data API `videos.list`: https://developers.google.com/youtube/v3/docs/videos/list
- YouTube Data API `search.list` and quota: https://developers.google.com/youtube/v3/docs/search/list, https://developers.google.com/youtube/v3/determine_quota_cost
- Python `tkinter`, `queue`, `threading`, `urllib.request` docs: https://docs.python.org/3/
- faster-whisper: https://github.com/SYSTRAN/faster-whisper
- vidIQ Outliers: https://vidiq.com/features/outliers/
- 1of10 Outlier Finder: https://1of10.com/outlier-finder
