#!/usr/bin/env python3
"""Collect YouTube captions or transcribe audio into timestamped SRT files."""
import argparse
import csv
import json
import os
import tempfile
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse, urlunparse
from zipfile import ZipFile, ZIP_DEFLATED


def source_url(value, kind):
    value = value.strip()
    markdown = re.fullmatch(r'\[[^\]]*\]\((https?://[^)]+)\)', value)
    if markdown:
        value = markdown.group(1)
    if value.startswith('@'):
        value = 'https://www.youtube.com/' + value
    if '://' not in value:
        value = 'https://' + value
    url = urlparse(value)
    if url.hostname not in {'youtube.com', 'www.youtube.com', 'm.youtube.com', 'youtu.be'}:
        raise ValueError('Enter a YouTube channel, playlist, or video URL (or @handle).')
    parts = url.path.strip('/').split('/')
    channel = parts[0].startswith('@') or parts[0] in {'channel', 'c', 'user'}
    if channel:
        base = parts[:1] if parts[0].startswith('@') else parts[:2]
        if len(base) < (1 if parts[0].startswith('@') else 2):
            raise ValueError('The channel URL is incomplete.')
        return urlunparse(('https', 'www.youtube.com', '/' + '/'.join(base + [kind]), '', '', ''))
    return value


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError('Must be at least 1')
    return number


def execute(command):
    try:
        return subprocess.run(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=240)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(command, 124, '', 'Timed out after 240 seconds')


def timestamp(seconds):
    milliseconds = max(0, round(seconds * 1000))
    hours, milliseconds = divmod(milliseconds, 3600000)
    minutes, milliseconds = divmod(milliseconds, 60000)
    seconds, milliseconds = divmod(milliseconds, 1000)
    return f'{hours:02}:{minutes:02}:{seconds:02},{milliseconds:03}'


def fetch_existing(video_id, target, language):
    """Fetch an existing caption track directly, avoiding full media extraction."""
    from youtube_transcript_api import YouTubeTranscriptApi
    from youtube_transcript_api.formatters import SRTFormatter
    from requests import Session
    class TimedSession(Session):
        def request(self, *args, **kwargs):
            kwargs.setdefault('timeout', 20)
            return super().request(*args, **kwargs)
    api = YouTubeTranscriptApi(http_client=TimedSession())
    tracks = list(api.list(video_id))
    pattern = re.compile(language)
    matches = [track for track in tracks if pattern.fullmatch(track.language_code)]
    matches.sort(key=lambda track: (track.is_generated, track.language_code != 'en'))
    if not matches:
        return False
    transcript = matches[0].fetch()
    text = SRTFormatter().format_transcript(transcript)
    if not text.strip():
        return False
    (target / f'{video_id}.{matches[0].language_code}.srt').write_text(text, encoding='utf-8')
    return True


class Transcriber:
    def __init__(self, args):
        self.args = args
        self.model = None

    def write(self, audio, output):
        if self.model is None:
            from faster_whisper import WhisperModel
            print('Loading speech model (first run downloads the model)…', flush=True)
            self.model = WhisperModel(self.args.model, device='cpu', compute_type='int8')
        segments, info = self.model.transcribe(str(audio), language=self.args.speech_language,
            beam_size=5, vad_filter=True)
        cues = []
        for segment in segments:
            text = segment.text.strip()
            if text and segment.end > segment.start:
                cues.append(f'{len(cues)+1}\n{timestamp(segment.start)} --> {timestamp(segment.end)}\n{text}\n')
        if cues:
            output.write_text('\n'.join(cues), encoding='utf-8')
        return len(cues)


def safe_name(value):
    value = re.sub(r'[\x00-\x1f/\\:*?"<>|]', '-', value).strip(' .')
    return value.encode('utf-8')[:180].decode('utf-8', errors='ignore') or 'Untitled'


def title_files(files, folder, title):
    output = []
    for source in files:
        stem = safe_name(title)
        destination = folder / (stem + '.srt')
        number = 2
        while destination.exists():
            destination = folder / f'{stem} ({number}).srt'
            number += 1
        source.rename(destination)
        output.append(destination)
    return output


def collect(args, runner=execute):
    url = source_url(args.url, args.kind)
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    base = [args.ytdlp, '--ignore-config', '--no-progress', '--socket-timeout', '30', '--retries', '2', '--extractor-retries', '2']
    if args.cookies_from_browser:
        base += ['--cookies-from-browser', args.cookies_from_browser]
    if getattr(args, 'picked', None):  # the window already listed the channel; use only the videos ticked there
        info = json.loads(Path(args.picked).read_text(encoding='utf-8'))
        args.count = len(info['entries'])
    else:
        print(f'Finding up to {args.count} videos…', flush=True)
        listing = runner(base + ['--flat-playlist', '--dump-single-json', '--skip-download', '--playlist-end', str(args.count), '--', url])
        if listing.returncode:
            raise RuntimeError('Could not list videos.\n' + listing.stderr[-3000:])
        try:
            info = json.loads(listing.stdout)
        except json.JSONDecodeError as exc:
            raise RuntimeError('YouTube returned an unreadable video listing.') from exc
    entries = info.get('entries') if 'entries' in info else [info]
    entries = list(entries or [])[:args.count]
    channel = info.get('channel') or info.get('uploader')
    if not channel:
        channel = next((e.get('channel') or e.get('uploader') for e in entries if e and (e.get('channel') or e.get('uploader'))), None)
    channel = channel or (urlparse(url).path.split('/')[1].lstrip('@')) or 'YouTube'
    media = getattr(args, 'download', 'transcripts')
    folder = Path(args.output).expanduser().resolve() / (safe_name(channel) + {'videos': ' - Videos', 'audio': ' - Audio'}.get(media, ' - Transcripts'))
    if folder.exists() or Path(str(folder) + '.zip').exists():
        folder = folder.parent / (folder.name + ' - ' + stamp)
    folder.mkdir(parents=True)
    rows = []
    transcriber = Transcriber(args)
    mode = getattr(args, 'mode', 'captions')
    try:
        for index, entry in enumerate(entries, 1):
            entry = entry or {}
            vid = entry.get('id', '')
            title = entry.get('title') or vid or 'Unavailable video'
            views = entry.get('view_count')  # rounded on Shorts (YouTube lists "2M views")
            print(f'[{index}/{len(entries)}] {title}', flush=True)
            if not re.fullmatch(r'[A-Za-z0-9_-]{11}', vid):
                rows.append(dict(title=title, views=views if isinstance(views, int) else '',url='', status='unavailable', files='', detail='Missing or invalid video ID'))
                continue
            video_url = 'https://www.youtube.com/watch?v=' + vid
            target = folder / f'{index:04d}-{vid}'
            target.mkdir()
            if media in ('videos', 'audio'):
                ext = 'mp4' if media == 'videos' else 'mp3'
                fetch = (['-f', 'bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/best', '--merge-output-format', 'mp4', '--remux-video', 'mp4']
                         if media == 'videos' else ['-f', 'bestaudio/best', '-x', '--audio-format', 'mp3'])
                result = runner(base + ['--no-playlist'] + fetch + ['-o', str(target / 'media.%(ext)s'), '--', video_url])
                downloaded = sorted(p for p in target.glob('*.' + ext) if p.stat().st_size > 0)
                files = []
                for path in downloaded:
                    stem = safe_name(f'{title} - {views:,} views' if isinstance(views, int) else title)
                    dest = folder / f'{stem}.{ext}'
                    suffix = 2
                    while dest.exists():
                        dest = folder / f'{stem} ({suffix}).{ext}'
                        suffix += 1
                    path.rename(dest)
                    files.append(dest)
                status = 'ok' if files and not result.returncode else 'failed'
                rows.append(dict(title=title, views=views if isinstance(views, int) else '',url=video_url, status=status,
                    files='; '.join(p.name for p in files), detail=result.stderr[-2000:] if result.returncode else ''))
                shutil.rmtree(target)
                print(f'  {status}: {len(files)} {ext.upper()} file(s)', flush=True)
                continue
            result = subprocess.CompletedProcess([], 0, '', '')
            direct_done = False
            if mode != 'transcribe' and ',' not in args.language:
                try:
                    fetch_existing(vid, target, args.language)
                    direct_done = True
                except Exception:
                    pass  # Fall back to yt-dlp when direct caption access fails.
            if mode != 'transcribe' and not direct_done:
                result = runner(base + ['--no-playlist', '--skip-download', '--write-subs', '--write-auto-subs',
                    '--sub-langs', args.language, '--sub-format', 'vtt/srt/best', '--convert-subs', 'srt',
                    '-o', str(target / '%(title).120B [%(id)s].%(ext)s'), '--', video_url])
            files = sorted(p for p in target.glob('*.srt') if p.stat().st_size > 0)
            status = ('ok' if result.returncode == 0 else 'partial') if files else ('failed' if result.returncode else 'no_captions')
            detail = result.stderr[-2000:].strip() if result.returncode else ('' if files else 'No captions matched the requested language.')
            if not files and mode != 'captions':
                try:
                    print('  Downloading audio for local transcription…', flush=True)
                    with tempfile.TemporaryDirectory(prefix='youtube-srt-') as temp:
                        audio = Path(temp) / 'audio.wav'
                        download = runner(base + ['--no-playlist', '-f', 'bestaudio/best', '-x',
                            '--audio-format', 'wav', '-o', str(Path(temp) / 'audio.%(ext)s'), '--', video_url])
                        if download.returncode or not audio.exists():
                            raise RuntimeError(download.stderr[-2000:] or 'No audio was downloaded.')
                        print('  Transcribing speech…', flush=True)
                        count = transcriber.write(audio, target / f'{vid}.transcribed.srt')
                        status = 'transcribed' if count else 'no_speech'
                        detail = 'Local speech recognition' if count else 'No speech detected.'
                    files = sorted(target.glob('*.srt'))
                except Exception as exc:
                    status, detail = 'failed', str(exc)[-2000:]
            files = title_files(files, folder, title)
            shutil.rmtree(target)
            rows.append(dict(title=title, views=views if isinstance(views, int) else '',url=video_url, status=status,
                files='; '.join(str(p.relative_to(folder)) for p in files), detail=detail))
            print(f'  {status}: {len(files)} SRT file(s)', flush=True)
    except KeyboardInterrupt:
        print('\nStopped. Saving completed results…')
    with (folder / 'report.csv').open('w', newline='', encoding='utf-8-sig') as handle:
        writer = csv.DictWriter(handle, fieldnames=['title', 'views', 'url', 'status', 'files', 'detail'])
        writer.writeheader()
        writer.writerows(rows)
    (folder / 'run.json').write_text(json.dumps(dict(source=url, requested=args.count, language=args.language,
        processed=len(rows), listed=len(entries)), indent=2), encoding='utf-8')
    extension = {'videos': 'mp4', 'audio': 'mp3'}.get(media, 'srt')
    count = len(list(folder.glob('*.' + extension)))
    print(f'\nSaved {count} {extension.upper()} file(s): {folder}')
    if args.zip:
        archive = Path(str(folder) + '.zip')
        with ZipFile(archive, 'w', ZIP_DEFLATED) as handle:
            for path in sorted(folder.rglob('*')):
                if path.is_file():
                    handle.write(path, path.relative_to(folder))
        print(f'ZIP: {archive}')
    print('See report.csv for skipped videos and errors.')
    return 0 if count else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('url', nargs='?', help='YouTube channel, @handle, playlist, or individual video')
    parser.add_argument('-n', '--count', type=positive, default=None, help='Number of videos to check (default: 10)')
    parser.add_argument('--download', choices=['transcripts', 'videos', 'audio'], default='transcripts', help='Select separate transcript, video or MP3 audio downloads')
    parser.add_argument('--kind', choices=['shorts', 'videos'], default='shorts', help='Channel tab (default: shorts)')
    parser.add_argument('--mode', choices=['auto', 'transcribe', 'captions'], default='auto', help='auto (default): fast existing captions then speech fallback; captions: existing captions only; transcribe: always use audio')
    parser.add_argument('--model', default='base', help='Whisper model, e.g. base or small (larger is slower)')
    parser.add_argument('--speech-language', default=None, help='Spoken language code, e.g. en; default: auto-detect')
    parser.add_argument('--language', default='en.*', help='yt-dlp language selector (default: en.*; e.g. es or all,-live_chat)')
    parser.add_argument('-o', '--output', default='/Users/yami/roblox animation/compatitor vids n transcript', help='Parent output directory')
    parser.add_argument('--zip', action=argparse.BooleanOptionalAction, default=True, help='Create ZIP (default: enabled)')
    parser.add_argument('--cookies-from-browser', help='Optional browser, e.g. chrome or firefox; only used if supplied')
    parser.add_argument('--picked', help='JSON file {"channel": ..., "entries": [{"id", "title", "view_count"}]} of videos to download instead of listing')
    args = parser.parse_args()
    try:
        import certifi
        os.environ.setdefault('SSL_CERT_FILE', certifi.where())
        os.environ.setdefault('REQUESTS_CA_BUNDLE', certifi.where())
    except ImportError:
        parser.error('Certificate bundle missing. Run: bash setup.sh')
    if not args.url:
        args.url = input('YouTube channel or video link: ').strip()
        if args.count is None:
            try:
                args.count = positive(input('How many videos? [10]: ').strip() or '10')
            except (ValueError, argparse.ArgumentTypeError):
                parser.error('Video count must be a positive integer.')
    args.count = args.count or 10
    local = Path(sys.executable).parent / 'yt-dlp'
    args.ytdlp = str(local) if local.exists() else shutil.which('yt-dlp')
    if not args.ytdlp or not shutil.which('ffmpeg'):
        parser.error('Missing yt-dlp or ffmpeg. Run: bash setup.sh')
    try:
        return collect(args)
    except (ValueError, RuntimeError, OSError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
