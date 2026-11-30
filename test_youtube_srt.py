import argparse
import contextlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from zipfile import ZipFile
from youtube_srt import source_url, collect, Transcriber, timestamp
from types import SimpleNamespace


class Tests(unittest.TestCase):
    def test_transcription_srt(self):
        self.assertEqual(timestamp(59.9999), '00:01:00,000')
        with tempfile.TemporaryDirectory() as directory:
            transcriber = Transcriber(SimpleNamespace(speech_language=None))
            class Model:
                def transcribe(self, *args, **kwargs):
                    return iter([SimpleNamespace(start=0.12, end=1.4, text=' Hello '),
                        SimpleNamespace(start=1.5, end=2.0, text=' ')]), None
            transcriber.model = Model()
            output = Path(directory) / 'test.srt'
            self.assertEqual(transcriber.write('dummy.wav', output), 1)
            self.assertEqual(output.read_text(), '1\n00:00:00,120 --> 00:00:01,400\nHello\n')

    def test_video_download_separate(self):
        with tempfile.TemporaryDirectory() as directory:
            args = argparse.Namespace(url='@example', kind='shorts', count=1, output=directory,
                ytdlp='yt-dlp', language='en.*', cookies_from_browser=None, zip=True, download='videos')
            calls = []
            def runner(cmd):
                calls.append(cmd)
                if '--flat-playlist' in cmd:
                    return subprocess.CompletedProcess(cmd, 0, json.dumps({'channel': 'Example',
                        'entries': [{'id': 'abcdefghijk', 'title': 'A Short'}]}), '')
                template = Path(cmd[cmd.index('-o') + 1])
                (template.parent / 'video.mp4').write_bytes(b'test media placeholder')
                return subprocess.CompletedProcess(cmd, 0, '', '')
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(collect(args, runner), 0)
            folder = Path(directory) / 'Example - Videos'
            self.assertTrue((folder / 'A Short.mp4').exists())
            self.assertFalse(list(folder.glob('*.srt')))
            self.assertNotIn('--write-subs', calls[1])
            self.assertNotIn('--skip-download', calls[1])

    def test_picked_audio_named_with_views(self):
        # the window passes a JSON list of ticked videos; audio comes out as MP3 named "title - views"
        with tempfile.TemporaryDirectory() as directory:
            picked = Path(directory) / 'picked.json'
            picked.write_text(json.dumps({'channel': 'Example', 'entries': [
                {'id': 'abcdefghijk', 'title': 'A Short', 'view_count': 2062778}]}))
            args = argparse.Namespace(url='@example', kind='shorts', count=None, output=directory, picked=str(picked),
                ytdlp='yt-dlp', language='en.*', cookies_from_browser=None, zip=False, download='audio')
            calls = []
            def runner(cmd):
                calls.append(cmd)
                (Path(cmd[cmd.index('-o') + 1]).parent / 'media.mp3').write_bytes(b'test audio placeholder')
                return subprocess.CompletedProcess(cmd, 0, '', '')
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(collect(args, runner), 0)
            folder = Path(directory) / 'Example - Audio'
            self.assertTrue((folder / 'A Short - 2,062,778 views.mp3').exists())
            self.assertEqual(len(calls), 1)  # no channel listing: the picked file replaces it
            self.assertIn('--audio-format', calls[0])
            self.assertIn('2062778', (folder / 'report.csv').read_text(encoding='utf-8-sig'))

    def test_urls(self):
        for value in ['@example', 'https://youtube.com/@example/videos', 'https://youtube.com/@example/shorts?x=1']:
            self.assertEqual(source_url(value, 'shorts'), 'https://www.youtube.com/@example/shorts')
        self.assertEqual(source_url('https://youtube.com/channel/UC123', 'videos'), 'https://www.youtube.com/channel/UC123/videos')
        url = 'https://youtube.com/shorts/abcdefghijk'
        self.assertEqual(source_url(url, 'shorts'), url)
        with self.assertRaises(ValueError):
            source_url('https://example.com/@test', 'shorts')

    def test_batch_and_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            args = argparse.Namespace(url='@example', kind='shorts', count=3, output=directory,
                ytdlp='yt-dlp', language='en.*', cookies_from_browser=None, zip=True)
            calls = []
            def runner(cmd):
                calls.append(cmd)
                if '--flat-playlist' in cmd:
                    return subprocess.CompletedProcess(cmd, 0, json.dumps({'entries': [
                        {'id': 'abcdefghijk', 'title': 'Good'}, {'id': '12345678901', 'title': 'Missing'},
                        {'id': 'ABCDEFGHIJK', 'title': 'Blocked'}]}), '')
                if cmd[-1].endswith('abcdefghijk'):
                    target = Path(cmd[cmd.index('-o') + 1]).parent / 'Good.en.srt'
                    target.write_text('1\n00:00:00,000 --> 00:00:01,000\nHello\n')
                if cmd[-1].endswith('ABCDEFGHIJK'):
                    return subprocess.CompletedProcess(cmd, 1, '', 'HTTP 429')
                return subprocess.CompletedProcess(cmd, 0, '', '')
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(collect(args, runner), 0)
            archive = next(Path(directory).glob('*.zip'))
            with ZipFile(archive) as z:
                self.assertEqual([n for n in z.namelist() if n.endswith('.srt')], ['Good.srt'])
                report = z.read('report.csv').decode('utf-8-sig')
                self.assertIn('no_captions', report)
                self.assertIn('failed', report)
                self.assertIn('HTTP 429', report)
            self.assertEqual(len(calls), 4)
            self.assertIn('--skip-download', calls[1])


if __name__ == '__main__':
    unittest.main()
