#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Moroccan Futsal – Local Server
Fetches ALL public videos from the YouTube channel using the InnerTube API.
No external API key required.
"""

import json
import urllib.request
import urllib.parse
import os
import sys
import threading
import time
from http.server import HTTPServer, BaseHTTPRequestHandler
import db  # local database module

# fix Windows console encoding
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

CHANNEL_ID  = 'UCv1twS8AEom1ZBnHh4TC3SQ'
SITE_DIR    = os.path.dirname(os.path.abspath(__file__))
CACHE_FILE  = os.path.join(SITE_DIR, 'data', 'videos.json')
PORT        = 8080

# Public InnerTube key used by YouTube's web client
IT_KEY = 'AIzaSyAO_FJ2SlqU8Q4STEHLGCilw_Y9_11qcW8'
IT_URL = f'https://www.youtube.com/youtubei/v1/browse?key={IT_KEY}&prettyPrint=false'

# Known params for the "Videos" tab (sorted by Latest)
VIDEOS_PARAMS = 'EgZ2aWRlb3PyBgQKAjoA'

_state = {
    'videos':     [],
    'playlists':  [],
    'status':     'loading',   # loading | done | error
    'progress':   0,
}

# ─────────────────────────────────────────────
# InnerTube
# ─────────────────────────────────────────────

def _context():
    return {'client': {
        'clientName': 'WEB',
        'clientVersion': '2.20240101.04.00',
        'hl': 'en', 'gl': 'US',
    }}

def _post(payload):
    body = json.dumps(payload).encode('utf-8')
    hdrs = {
        'Content-Type': 'application/json',
        'User-Agent': ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                       'AppleWebKit/537.36 (KHTML, like Gecko) '
                       'Chrome/121.0.0.0 Safari/537.36'),
        'X-YouTube-Client-Name': '1',
        'X-YouTube-Client-Version': '2.20240101.04.00',
        'Origin': 'https://www.youtube.com',
        'Referer': 'https://www.youtube.com/',
    }
    req = urllib.request.Request(IT_URL, data=body, headers=hdrs, method='POST')
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode('utf-8'))

def _get_text(obj):
    if not isinstance(obj, dict):
        return ''
    if 'simpleText' in obj:
        return obj['simpleText']
    if 'runs' in obj:
        return ''.join(r.get('text', '') for r in obj['runs'])
    return ''

def _discover_videos_params():
    """Hit the channel page and extract the Videos tab params."""
    data  = _post({'browseId': CHANNEL_ID, 'context': _context()})
    tabs  = (data.get('contents', {})
                 .get('twoColumnBrowseResultsRenderer', {})
                 .get('tabs', []))
    for tab in tabs:
        tr = tab.get('tabRenderer', {})
        ep = tr.get('endpoint', {}).get('browseEndpoint', {})
        url = tr.get('endpoint', {}).get('commandMetadata', {}).get('webCommandMetadata', {}).get('url', '')
        if '/videos' in url:
            return ep.get('params', VIDEOS_PARAMS)
    return VIDEOS_PARAMS

def _extract_video(vr):
    vid = vr.get('videoId', '')
    if not vid:
        return None
    title  = _get_text(vr.get('title', {})) or 'بدون عنوان'
    thumbs = vr.get('thumbnail', {}).get('thumbnails', [])
    thumb  = (thumbs[-1]['url'].split('?')[0] if thumbs
              else f'https://img.youtube.com/vi/{vid}/hqdefault.jpg')
    duration = _get_text(vr.get('lengthText', {}))
    pub_rel  = _get_text(vr.get('publishedTimeText', {}))
    views    = _get_text(vr.get('viewCountText', {}))
    return {
        'videoId':  vid,
        'title':    title,
        'thumb':    thumb,
        'duration': duration,
        'published': pub_rel,
        'views':    views,
    }

def _walk(items):
    videos = []
    token  = None
    for item in (items or []):
        if 'richItemRenderer' in item:
            content = item['richItemRenderer'].get('content', {})
            vr = content.get('videoRenderer') or content.get('reelItemRenderer')
            if vr:
                v = _extract_video(vr)
                if v:
                    videos.append(v)
        elif 'continuationItemRenderer' in item:
            ce = item['continuationItemRenderer'].get('continuationEndpoint', {})
            token = ce.get('continuationCommand', {}).get('token')
    return videos, token

def _get_selected_tab_contents(data):
    tabs = (data.get('contents', {})
               .get('twoColumnBrowseResultsRenderer', {})
               .get('tabs', []))
    for tab in tabs:
        tr = tab.get('tabRenderer', {})
        if tr.get('selected'):
            content = tr.get('content', {})
            if 'richGridRenderer' in content:
                return content['richGridRenderer'].get('contents', [])
    return []

# ─────────────────────────────────────────────
# Fetch all videos
# ─────────────────────────────────────────────

def fetch_videos():
    print('\n[+] جاري جلب الفيديوهات من يوتوب...')
    all_videos = []
    try:
        # discover correct params
        try:
            params = _discover_videos_params()
        except Exception:
            params = VIDEOS_PARAMS
        print(f'    params: {params}')

        # initial request
        data     = _post({'browseId': CHANNEL_ID, 'params': params, 'context': _context()})
        contents = _get_selected_tab_contents(data)
        videos, token = _walk(contents)
        all_videos.extend(videos)
        _state['progress'] = len(all_videos)
        print(f'    صفحة 1: {len(videos)} فيديو (مجموع: {len(all_videos)})')

        # paginate
        page = 2
        while token:
            try:
                data2   = _post({'continuation': token, 'context': _context()})
                actions = data2.get('onResponseReceivedActions', [])
                items2  = []
                for action in actions:
                    items2.extend(action.get('appendContinuationItemsAction', {}).get('continuationItems', []))
                new_videos, token = _walk(items2)
                all_videos.extend(new_videos)
                _state['progress'] = len(all_videos)
                print(f'    صفحة {page}: {len(new_videos)} فيديو (مجموع: {len(all_videos)})')
                page += 1
                if not new_videos:
                    break
                time.sleep(0.25)
            except Exception as e:
                print(f'    [!] خطأ صفحة {page}: {e}')
                break

        if all_videos:
            os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
            with open(CACHE_FILE, 'w', encoding='utf-8') as f:
                json.dump({'videos': all_videos, 'count': len(all_videos)}, f,
                          ensure_ascii=False, indent=2)
            _state['videos'] = all_videos
            _state['status'] = 'done'
            print(f'\n[✓] تم جلب {len(all_videos)} فيديو!')
            # save to database if available
            if db.is_available():
                db.save_videos(all_videos)
        else:
            _state['status'] = 'error'
            print('[✗] لم يتم جلب أي فيديو.')

    except Exception as e:
        _state['status'] = 'error'
        print(f'[✗] خطأ: {e}')
        import traceback; traceback.print_exc()


def fetch_playlists():
    print('[+] جاري جلب قوائم التشغيل...')
    try:
        data  = _post({'browseId': CHANNEL_ID, 'params': 'EglwbGF5bGlzdHMQAhgD', 'context': _context()})
        tabs  = (data.get('contents', {})
                     .get('twoColumnBrowseResultsRenderer', {})
                     .get('tabs', []))
        lists = []
        for tab in tabs:
            tr = tab.get('tabRenderer', {})
            if not tr.get('selected'):
                continue
            content = tr.get('content', {})
            sl = content.get('sectionListRenderer', {})
            for sec in sl.get('contents', []):
                isr = sec.get('itemSectionRenderer', {})
                for item in isr.get('contents', []):
                    grid = item.get('gridRenderer', {})
                    for gi in grid.get('items', []):
                        plr = gi.get('gridPlaylistRenderer', {})
                        if plr:
                            pid   = plr.get('playlistId', '')
                            title = _get_text(plr.get('title', {}))
                            thumbs = plr.get('thumbnail', {}).get('thumbnails', [])
                            thumb = thumbs[-1]['url'] if thumbs else ''
                            count = _get_text(plr.get('videoCountText', {}))
                            if pid:
                                lists.append({'id': pid, 'title': title,
                                              'thumb': thumb, 'count': count})
        _state['playlists'] = lists
        print(f'[✓] {len(lists)} قائمة تشغيل.')
        if db.is_available():
            db.save_playlists(lists)
    except Exception as e:
        print(f'[!] خطأ قوائم التشغيل: {e}')


# ─────────────────────────────────────────────
# HTTP Server
# ─────────────────────────────────────────────

class Handler(BaseHTTPRequestHandler):

    def log_message(self, *_):
        pass

    def _json(self, data, code=200):
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _file(self, path, ct):
        try:
            with open(path, 'rb') as f:
                body = f.read()
            self.send_response(200)
            self.send_header('Content-Type', ct)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except FileNotFoundError:
            self.send_response(404); self.end_headers()

    def do_POST(self):
        p = urllib.parse.urlparse(self.path).path
        length = int(self.headers.get('Content-Length', 0))
        body = {}
        if length:
            try:
                body = json.loads(self.rfile.read(length).decode('utf-8'))
            except Exception:
                pass
        vid = body.get('videoId', '')

        if p == '/api/favorites/add':
            ok = db.add_favorite(vid) if vid else False
            self._json({'ok': ok})

        elif p == '/api/favorites/remove':
            ok = db.remove_favorite(vid) if vid else False
            self._json({'ok': ok})

        elif p == '/api/hidden/add':
            ok = db.hide_video(vid) if vid else False
            self._json({'ok': ok})

        elif p == '/api/hidden/remove':
            ok = db.unhide_video(vid) if vid else False
            self._json({'ok': ok})

        elif p == '/api/customcats/save':
            cat_map   = body.get('customCatMap', {})
            user_cats = body.get('userCats', [])
            ok = db.save_custom_cats(cat_map, user_cats)
            self._json({'ok': ok})

        else:
            self.send_response(404); self.end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_GET(self):
        p = urllib.parse.urlparse(self.path).path

        if p == '/api/videos':
            if _state['status'] == 'done' and _state['videos']:
                self._json({'status': 'done', 'videos': _state['videos'],
                            'count': len(_state['videos'])})
            elif os.path.exists(CACHE_FILE):
                with open(CACHE_FILE, encoding='utf-8') as f:
                    cached = json.load(f)
                self._json({'status': 'done', **cached})
            elif _state['status'] == 'loading':
                self._json({'status': 'loading', 'count': _state['progress']})
            else:
                self._json({'status': 'error', 'videos': [], 'count': 0})

        elif p == '/api/playlists':
            self._json({'playlists': _state['playlists'], 'count': len(_state['playlists'])})

        elif p == '/api/db/status':
            self._json({'db_available': db.is_available(), 'psycopg2': db._PG_AVAILABLE})

        elif p == '/api/favorites':
            self._json({'favorites': db.get_favorites()})

        elif p == '/api/hidden':
            self._json({'hidden': db.get_hidden()})

        elif p == '/api/customcats':
            data = db.load_custom_cats()
            self._json(data)

        elif p == '/api/status':
            self._json({'status': _state['status'], 'progress': _state['progress']})

        elif p == '/api/refresh':
            _state['status']   = 'loading'
            _state['progress'] = 0
            threading.Thread(target=fetch_videos,    daemon=True).start()
            threading.Thread(target=fetch_playlists, daemon=True).start()
            self._json({'status': 'refreshing'})

        elif p in ('/', '/index.html'):
            self._file(os.path.join(SITE_DIR, 'index.html'), 'text/html; charset=utf-8')

        else:
            fp = os.path.join(SITE_DIR, p.lstrip('/'))
            if os.path.isfile(fp):
                ext = fp.rsplit('.', 1)[-1].lower() if '.' in fp else ''
                ct_map = {'html': 'text/html', 'css': 'text/css',
                          'js': 'application/javascript', 'json': 'application/json',
                          'png': 'image/png', 'jpg': 'image/jpeg', 'ico': 'image/x-icon'}
                self._file(fp, ct_map.get(ext, 'application/octet-stream'))
            else:
                self.send_response(404); self.end_headers()


# ─────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────

if __name__ == '__main__':
    print('=' * 52)
    print('  Moroccan Futsal – Local Website Server')
    print('=' * 52)

    # load cache if exists
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, encoding='utf-8') as f:
                cached = json.load(f)
            _state['videos'] = cached.get('videos', [])
            _state['status'] = 'done'
            print(f'[✓] الكاش: {len(_state["videos"])} فيديو.')
        except Exception:
            pass

    # ensure DB schema is up to date
    db.ensure_tables()

    # always refresh in background
    threading.Thread(target=fetch_videos,    daemon=True).start()
    threading.Thread(target=fetch_playlists, daemon=True).start()

    port = PORT
    for attempt in range(3):
        try:
            server = HTTPServer(('localhost', port), Handler)
            break
        except OSError:
            port += 1
    else:
        print(f'[✗] لا يمكن فتح منفذ.')
        sys.exit(1)

    try:
        import webbrowser
        webbrowser.open(f'http://localhost:{port}')
    except Exception:
        pass

    print(f'\n[✓] السيرفر: http://localhost:{port}')
    print('[i] افتح هذا الرابط في المتصفح')
    print('[i] اضغط Ctrl+C للإيقاف\n')

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n[i] توقف السيرفر.')
