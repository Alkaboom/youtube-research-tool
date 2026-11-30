#!/usr/bin/env python3
"""YouTube research window: list a channel's videos with views, upload date and "vs average",
sort by latest or popular, filter by week/month/year, tick videos, then download them with youtube_srt.py."""
import csv, json, os, queue, ssl, subprocess, sys, tempfile, threading, tkinter as tk, urllib.parse, urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from tkinter import filedialog, ttk
import certifi, yt_dlp
from youtube_srt import source_url

os.environ.setdefault('SSL_CERT_FILE', certifi.where())
HERE = Path(__file__).parent
API_KEY_FILE = HERE / 'youtube_api_key.txt'  # optional; kept out of Git by .gitignore
SCAN = 300  # popular / date filters look through this many recent uploads, then sort them
DAYS = {'Week': 7, 'Month': 30, 'Year': 365, 'All': None}
state = {'channel': '', 'rows': [], 'picked': set()}
jobs = queue.Queue()  # background threads put work here; poll() applies it in the window's own thread

root = tk.Tk()
root.title('YouTube Research')
root.geometry('1100x760')
# Charcoal theme with one accent colour: blue marks what you can act on (Find, Download, ticks, hits).
BG, SURFACE, PICKED, LINE = '#16171a', '#1f2024', '#2a2d36', '#26272c'
TEXT, MUTED, ACCENT, ON_ACCENT = '#e6e6e6', '#6c6c73', '#5b8cff', '#0b1020'
style = ttk.Style(); style.theme_use('clam')  # 'clam' is the built-in theme that accepts custom colours
style.configure('.', font=('Helvetica', 14), background=BG, foreground=TEXT, bordercolor=LINE,
                lightcolor=SURFACE, darkcolor=SURFACE, troughcolor=BG, focuscolor=ACCENT)
style.configure('Muted.TLabel', foreground=MUTED, font=('Helvetica', 12))
style.configure('Big.TLabel', font=('Helvetica', 22))
style.configure('Hit.TLabel', font=('Helvetica', 22), foreground=ACCENT)
style.configure('TButton', background=SURFACE, foreground=TEXT, borderwidth=0, padding=(14, 8))
# 'active' (mouse over) is set to the normal colour so nothing changes on hover; only 'disabled' looks different
style.map('TButton', background=[('active', SURFACE), ('disabled', BG)], foreground=[('disabled', MUTED)])
style.configure('Accent.TButton', background=ACCENT, foreground=ON_ACCENT, font=('Helvetica', 14, 'bold'))
style.map('Accent.TButton', background=[('active', ACCENT), ('disabled', PICKED)])
style.configure('Pill.Toolbutton', background=BG, foreground=MUTED, borderwidth=0, padding=(12, 5))
style.map('Pill.Toolbutton', background=[('selected', PICKED), ('active', BG)],
          foreground=[('selected', TEXT), ('disabled', '#3a3b40')])
for widget in ('TEntry', 'TSpinbox'):
    style.configure(widget, fieldbackground=SURFACE, foreground=TEXT, insertcolor=TEXT, borderwidth=0,
                    arrowcolor=MUTED, background=SURFACE, padding=8)
style.configure('Treeview', background=BG, fieldbackground=BG, foreground=TEXT, rowheight=34, borderwidth=0,
                bordercolor=BG, lightcolor=BG, darkcolor=BG, font=('Helvetica', 13))
style.configure('Treeview.Heading', background=BG, foreground=MUTED, borderwidth=0, font=('Helvetica', 12), padding=6)
style.map('Treeview.Heading', background=[('active', BG)])
style.configure('Vertical.TScrollbar', background=SURFACE, troughcolor=BG, bordercolor=BG, lightcolor=SURFACE,
                darkcolor=SURFACE, arrowcolor=MUTED, borderwidth=0)
root.configure(background=BG)
frame = ttk.Frame(root, padding=16); frame.pack(fill='both', expand=True)

def choice(parent, label, var, options, command=None):  # a row of radio buttons with a small label above
    box = ttk.Frame(parent); box.pack(side='left', padx=(0, 28))
    if label:
        ttk.Label(box, text=label, style='Muted.TLabel').pack(anchor='w', pady=(0, 4))
    buttons = [ttk.Radiobutton(box, text=text, variable=var, value=value, command=command, style='Pill.Toolbutton') for text, value in options]
    for b in buttons:
        b.pack(side='left', padx=(0, 4))
    return buttons

top = ttk.Frame(frame); top.pack(fill='x')
link = ttk.Entry(top, font=('Helvetica', 15)); link.pack(side='left', fill='x', expand=True)
count = ttk.Spinbox(top, from_=1, to=SCAN, increment=10, width=5, command=lambda: find_videos()); count.set(20); count.pack(side='left', padx=8)
find = ttk.Button(top, text='Find videos', style='Accent.TButton', command=lambda: find_videos()); find.pack(side='left')
ttk.Button(top, text='↻ Refresh', command=lambda: find_videos(force=True)).pack(side='left', padx=(8, 0))

kind, sort, days, what = tk.StringVar(value='shorts'), tk.StringVar(value='Latest'), tk.StringVar(value='All'), tk.StringVar(value='transcripts')
filters = ttk.Frame(frame); filters.pack(fill='x', pady=16)
changed = lambda: find_videos()  # clicking a filter shows the result at once (from the saved list when it can)
choice(filters, 'Type', kind, [('Shorts', 'shorts'), ('Long form', 'videos')], changed)
choice(filters, 'Sort by', sort, [('Latest', 'Latest'), ('Popular', 'Popular')], changed)
day_buttons = choice(filters, 'Uploaded (popular only)', days, [(d, d) for d in DAYS], changed)

stats = ttk.Frame(frame); stats.pack(fill='x')
numbers = {}
for name in ('Videos shown', 'Average views', 'Outliers (3x+)'):
    box = ttk.Frame(stats, padding=(0, 0, 40, 0)); box.pack(side='left')
    ttk.Label(box, text=name, style='Muted.TLabel').pack(anchor='w')
    numbers[name] = ttk.Label(box, text='–', style='Hit.TLabel' if name.startswith('Outliers') else 'Big.TLabel'); numbers[name].pack(anchor='w')
ttk.Label(stats, text='blue = 3x+ the average  ·  white = normal  ·  grey = under half', style='Muted.TLabel').pack(side='left', anchor='s')
every = ttk.Button(stats, text='Select all', command=lambda: tick_all()); every.pack(side='right', anchor='s')
note = ttk.Label(frame, text='', style='Muted.TLabel'); note.pack(anchor='w', pady=(6, 0))

holder = ttk.Frame(frame); holder.pack(fill='both', expand=True, pady=10)
table = ttk.Treeview(holder, columns=('pick', 'title', 'views', 'uploaded', 'avg'), show='headings', height=10)
for col, text, width in (('pick', '', 40), ('title', 'Title', 560), ('views', 'Views', 120), ('uploaded', 'Uploaded', 140), ('avg', 'vs avg', 90)):
    table.heading(col, text=text); table.column(col, width=width, anchor='w' if col == 'title' else 'center')
table.configure(selectmode='none'); table.tag_configure('ticked', background=PICKED)
table.tag_configure('hit', foreground=ACCENT); table.tag_configure('low', foreground=MUTED)
bar = ttk.Scrollbar(holder, orient='vertical', command=table.yview); table.configure(yscrollcommand=bar.set)
bar.pack(side='right', fill='y'); table.pack(side='left', fill='both', expand=True)

bottom = ttk.Frame(frame); bottom.pack(fill='x')
folder = tk.StringVar(value=str(Path.home() / 'Downloads' / 'YouTube Research'))
ttk.Button(bottom, text='Save to…', command=lambda: folder.set(filedialog.askdirectory(initialdir=folder.get()) or folder.get())).pack(side='left')
shown = tk.StringVar(); folder.trace_add('write', lambda *_: shown.set('…/' + Path(folder.get()).name)); folder.set(folder.get())
ttk.Label(bottom, textvariable=shown, style='Muted.TLabel').pack(side='left', padx=8)  # only the folder's own name fits
download = ttk.Button(bottom, text='Download ticked', style='Accent.TButton'); download.pack(side='right')
ttk.Button(bottom, text='Export CSV', command=lambda: export()).pack(side='right', padx=8)
choice(bottom, '', what, [('Transcripts', 'transcripts'), ('Videos', 'videos'), ('Audio', 'audio'), ('Both', 'both')])
log = tk.Text(frame, height=5, font=('Menlo', 12), relief='flat', bg=SURFACE, fg=MUTED, insertbackground=TEXT,
              highlightthickness=0, padx=10, pady=8); log.pack(fill='x', pady=(10, 0))

def short(n):
    return '–' if n is None else f'{n/1e6:.1f}M' if n >= 1e6 else f'{n/1e3:.0f}K' if n >= 1e3 else str(n)

def day(e):  # 'YYYYMMDD' or None; the Python API gives a timestamp where the command line prints a date
    ts = e.get('timestamp')
    return e.get('upload_date') or (datetime.fromtimestamp(ts).strftime('%Y%m%d') if ts else None)

def exact(entries):  # YouTube Data API: exact views + real upload dates, 50 videos per request (1 quota unit each)
    api_key = API_KEY_FILE.read_text().strip() if API_KEY_FILE.exists() else ''
    if not api_key:
        return False
    for start in range(0, len(entries), 50):
        batch = {e['id']: e for e in entries[start:start + 50]}
        query = urllib.parse.urlencode({'part': 'snippet,statistics', 'id': ','.join(batch), 'key': api_key,
                                        'fields': 'items(id,snippet(publishedAt),statistics(viewCount))'})
        with urllib.request.urlopen('https://www.googleapis.com/youtube/v3/videos?' + query, timeout=30,
                                    context=ssl.create_default_context(cafile=certifi.where())) as reply:
            for item in json.load(reply).get('items', []):
                e = batch[item['id']]
                e['view_count'] = int(item['statistics'].get('viewCount', 0))
                e['upload_date'] = item['snippet']['publishedAt'][:10].replace('-', '')  # '2026-11-27T…' -> '20261127'
    return True

def listing(key, n):  # background thread: ask YouTube for the channel's video list (no downloads)
    options = {'extract_flat': True, 'playlistend': n, 'quiet': True, 'no_warnings': True,
               'extractor_args': {'youtubetab': {'approximate_date': ['']}}}
    try:
        info = yt_dlp.YoutubeDL(options).extract_info(key[0], download=False)
        try:
            source = 'exact (YouTube API)' if exact([e for e in info.get('entries') or [] if e and e.get('id')]) else 'rounded (no API key)'
        except Exception as exc:  # API down, quota used up or bad key: keep yt-dlp's rounded numbers
            source = f'rounded (YouTube API failed: {getattr(exc, "code", exc)})'
        info['_numbers'] = source
        jobs.put(('listed', {'key': key, 'scan': n, 'info': info}))
    except Exception as exc:
        jobs.put(('failed', str(exc).replace('ERROR: ', '')))

def find_videos(force=False):
    popular = sort.get() == 'Popular'
    if not popular:
        days.set('All')  # Latest ignores the date filter, so reset it instead of leaving Week/Month/Year lit
    for b in day_buttons:
        b.state(['!disabled'] if popular else ['disabled'])
    if not link.get().strip() or 'disabled' in find.state():  # nothing typed, or a listing is already running
        return
    try:
        key, n = (source_url(link.get(), kind.get()), kind.get()), int(count.get())
    except ValueError as exc:
        log.insert('end', f'{exc}\n'); return
    need = max(n, SCAN)  # always the last SCAN uploads, so "vs avg" means the same in Latest and Popular
    saved = state.get('saved')
    if not force and saved and saved['key'] == key and saved['scan'] >= need:
        show(saved['info']); return  # re-sort the list we already have: instant, no request to YouTube
    find.state(['disabled']); log.delete('1.0', 'end'); log.insert('end', f'Listing up to {need} videos…\n')
    threading.Thread(target=listing, args=(key, need), daemon=True).start()

def show(info):  # filter, sort and fill the table from a listing
    entries = [e for e in info.get('entries') or [info] if e and e.get('id')]
    views = [e['view_count'] for e in entries if isinstance(e.get('view_count'), int)]
    average = sum(views) / len(views) if views else 0
    rows, warn = entries, ''
    if sort.get() == 'Popular' and DAYS[days.get()]:
        cutoff = (date.today() - timedelta(days=DAYS[days.get()])).strftime('%Y%m%d')
        if any(day(e) for e in entries):
            rows = [e for e in entries if (day(e) or '0') >= cutoff]
        else:
            warn = 'YouTube does not send upload dates for Shorts in a channel list, so the date filter is off.'
    if sort.get() == 'Popular':
        rows = sorted(rows, key=lambda e: e.get('view_count') or 0, reverse=True)
    rows = rows[:int(count.get())]
    state.update(channel=info.get('channel') or info.get('uploader') or 'YouTube', rows=rows, picked=set())
    every.config(text='Select all')  # a new list starts with nothing ticked
    table.delete(*table.get_children())
    for e in rows:
        ratio = (e.get('view_count') or 0) / average if average else 0
        d = day(e)
        table.insert('', 'end', iid=e['id'], tags=('hit',) if ratio >= 3 else ('low',) if ratio < .5 else (),
                     values=('○', e.get('title', ''), f"{e['view_count']:,}" if isinstance(e.get('view_count'), int) else '–',
                             datetime.strptime(d, '%Y%m%d').strftime('%d %b %Y') if d else '–', f'{ratio:.1f}x'))
    numbers['Videos shown'].config(text=len(rows)); numbers['Average views'].config(text=short(int(average)))
    numbers['Outliers (3x+)'].config(text=sum(1 for e in rows if average and (e.get('view_count') or 0) >= 3 * average))
    empty = '' if rows else '  No videos in this period.' if entries else '  No videos found.'
    note.config(text=(warn + empty + (f'  Average is over the {len(entries)} newest uploads. Views and dates: {info.get("_numbers", "rounded")}.' if entries else '')).strip())
    log.insert('end', f'{state["channel"]}: {len(entries)} listed, {len(rows)} shown. Click rows to tick them.\n')

def tick(row, on):  # tick or untick one row: the dot, the lighter band, and the set of picked videos
    state['picked'] = state['picked'] | {row} if on else state['picked'] - {row}
    table.set(row, 'pick', '●' if on else '○')
    tags = set(table.item(row, 'tags')) - {'ticked'}
    table.item(row, tags=tuple(tags | ({'ticked'} if on else set())))
    every.config(text='Clear all' if state['picked'] and len(state['picked']) == len(table.get_children()) else 'Select all')

def toggle(event):  # clicking a row flips its tick
    row = table.identify_row(event.y)
    if row:
        tick(row, row not in state['picked'])

def tick_all():  # Select all ticks every row shown; when all are already ticked it becomes Clear all
    rows = table.get_children()
    on = len(state['picked']) < len(rows)
    for row in rows:
        tick(row, on)

def export():
    if state['rows']:
        Path(folder.get()).mkdir(parents=True, exist_ok=True)
        path = Path(folder.get()) / f'{state["channel"]} - list {datetime.now():%Y%m%d-%H%M}.csv'
        with path.open('w', newline='', encoding='utf-8-sig') as handle:
            out = csv.writer(handle); out.writerow(['title', 'views', 'uploaded', 'vs avg', 'url'])
            for e in state['rows']:
                v = table.item(e['id'], 'values')
                out.writerow([e.get('title'), e.get('view_count'), v[3], v[4], 'https://www.youtube.com/watch?v=' + e['id']])
        log.insert('end', f'Saved {path}\n')

def run(cmds):  # background thread: run the tool once per download type and pass its output to the window
    for cmd in cmds:
        proc = subprocess.Popen(cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True)
        for line in proc.stdout:
            jobs.put(('log', line))
        proc.wait()
    jobs.put(('done', None))

def download_ticked():
    picked = [e for e in state['rows'] if e['id'] in state['picked']]
    if not picked:
        log.insert('end', 'Tick at least one video first.\n'); return
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as handle:
        json.dump({'channel': state['channel'], 'entries': [{k: e.get(k) for k in ('id', 'title', 'view_count')} for e in picked]}, handle)
    picks = ['transcripts', 'videos'] if what.get() == 'both' else [what.get()]
    cmds = [[sys.executable, str(HERE / 'youtube_srt.py'), link.get().strip(), '--picked', handle.name,
             '--download', p, '--kind', kind.get(), '--output', folder.get()] for p in picks]
    download.state(['disabled']); log.delete('1.0', 'end')
    threading.Thread(target=run, args=(cmds,), daemon=True).start()

def poll():  # runs every 200 ms in the window's thread; the only place background results touch the window
    while not jobs.empty():
        kind_, data = jobs.get()
        if kind_ == 'listed':
            state['saved'] = data; find.state(['!disabled']); show(data['info'])
        elif kind_ == 'failed':  # clear the old list so it is never mistaken for the new choice
            state.update(rows=[], picked=set(), saved=None); table.delete(*table.get_children())
            for label in numbers.values():
                label.config(text='–')
            if 'does not have a' in data:  # YouTube's wording when a channel has no Shorts or no long videos
                data = f'This channel has no {"long-form videos" if kind.get() == "videos" else "Shorts"}.'
            note.config(text=data); log.insert('end', data + '\n')
            find.state(['!disabled'])
        elif kind_ == 'done':
            download.state(['!disabled'])
        else:
            log.insert('end', data); log.see('end')
            find.state(['!disabled'])
    root.after(200, poll)

download.config(command=download_ticked)
table.bind('<Button-1>', toggle); link.bind('<Return>', lambda e: find_videos())
poll(); find_videos()  # greys out the date filter while Latest is selected
if __name__ == '__main__':
    root.mainloop()
