#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Database module for Moroccan Futsal Website.
Connects to the PostgreSQL Docker container.
Falls back gracefully if DB is not available.
"""

import json
import os

# optional psycopg2 – graceful fallback if not installed
try:
    import psycopg2
    import psycopg2.extras
    _PG_AVAILABLE = True
except ImportError:
    _PG_AVAILABLE = False

DB_CONFIG = {
    'host':     os.getenv('DB_HOST',     'localhost'),
    'port':     int(os.getenv('DB_PORT', '5434')),
    'dbname':   os.getenv('DB_NAME',     'moroccan_futsal'),
    'user':     os.getenv('DB_USER',     'futsal_user'),
    'password': os.getenv('DB_PASSWORD', 'futsal_pass_2024'),
}

_conn = None

def get_conn():
    global _conn
    if not _PG_AVAILABLE:
        return None
    try:
        if _conn is None or _conn.closed:
            _conn = psycopg2.connect(**DB_CONFIG)
            _conn.autocommit = True
        return _conn
    except Exception as e:
        print(f'[DB] connection error: {e}')
        return None

def is_available():
    return get_conn() is not None

# ─────────────────────────────────────────────
# Schema Migration (safe – IF NOT EXISTS)
# ─────────────────────────────────────────────

def ensure_tables():
    """Create any tables that may not exist yet (safe to run multiple times)."""
    conn = get_conn()
    if not conn:
        return
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS site_settings (
                    key        VARCHAR(100) PRIMARY KEY,
                    value      TEXT         NOT NULL DEFAULT '{}',
                    updated_at TIMESTAMP    DEFAULT NOW()
                )
            """)
        print('[DB] ensure_tables: site_settings OK')
    except Exception as e:
        print(f'[DB] ensure_tables error: {e}')

# ─────────────────────────────────────────────
# Videos
# ─────────────────────────────────────────────

def save_videos(videos: list):
    conn = get_conn()
    if not conn:
        return False
    try:
        with conn.cursor() as cur:
            psycopg2.extras.execute_values(cur, """
                INSERT INTO videos (video_id, title, thumb, duration, published, views, updated_at)
                VALUES %s
                ON CONFLICT (video_id) DO UPDATE
                    SET title=EXCLUDED.title, thumb=EXCLUDED.thumb,
                        duration=EXCLUDED.duration, published=EXCLUDED.published,
                        views=EXCLUDED.views, updated_at=NOW()
            """, [(v['videoId'], v['title'], v.get('thumb',''),
                   v.get('duration',''), v.get('published',''), v.get('views',''))
                  for v in videos])
        print(f'[DB] saved {len(videos)} videos.')
        return True
    except Exception as e:
        print(f'[DB] save_videos error: {e}')
        return False

def load_videos() -> list:
    conn = get_conn()
    if not conn:
        return []
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute('SELECT video_id,title,thumb,duration,published,views FROM videos ORDER BY published DESC')
            rows = cur.fetchall()
        return [{'videoId': r['video_id'], 'title': r['title'], 'thumb': r['thumb'],
                 'duration': r['duration'], 'published': r['published'], 'views': r['views']}
                for r in rows]
    except Exception as e:
        print(f'[DB] load_videos error: {e}')
        return []

# ─────────────────────────────────────────────
# Favorites
# ─────────────────────────────────────────────

def add_favorite(video_id: str) -> bool:
    conn = get_conn()
    if not conn:
        return False
    try:
        with conn.cursor() as cur:
            cur.execute('INSERT INTO favorites (video_id) VALUES (%s) ON CONFLICT DO NOTHING', (video_id,))
        return True
    except Exception as e:
        print(f'[DB] add_favorite error: {e}')
        return False

def remove_favorite(video_id: str) -> bool:
    conn = get_conn()
    if not conn:
        return False
    try:
        with conn.cursor() as cur:
            cur.execute('DELETE FROM favorites WHERE video_id=%s', (video_id,))
        return True
    except Exception as e:
        print(f'[DB] remove_favorite error: {e}')
        return False

def get_favorites() -> list:
    conn = get_conn()
    if not conn:
        return []
    try:
        with conn.cursor() as cur:
            cur.execute('SELECT video_id FROM favorites ORDER BY added_at DESC')
            return [r[0] for r in cur.fetchall()]
    except Exception as e:
        print(f'[DB] get_favorites error: {e}')
        return []

# ─────────────────────────────────────────────
# Hidden Videos
# ─────────────────────────────────────────────

def hide_video(video_id: str) -> bool:
    conn = get_conn()
    if not conn:
        return False
    try:
        with conn.cursor() as cur:
            cur.execute('INSERT INTO hidden_videos (video_id) VALUES (%s) ON CONFLICT DO NOTHING', (video_id,))
        return True
    except Exception as e:
        print(f'[DB] hide_video error: {e}')
        return False

def unhide_video(video_id: str) -> bool:
    conn = get_conn()
    if not conn:
        return False
    try:
        with conn.cursor() as cur:
            cur.execute('DELETE FROM hidden_videos WHERE video_id=%s', (video_id,))
        return True
    except Exception as e:
        print(f'[DB] unhide_video error: {e}')
        return False

def get_hidden() -> list:
    conn = get_conn()
    if not conn:
        return []
    try:
        with conn.cursor() as cur:
            cur.execute('SELECT video_id FROM hidden_videos ORDER BY hidden_at DESC')
            return [r[0] for r in cur.fetchall()]
    except Exception as e:
        print(f'[DB] get_hidden error: {e}')
        return []

# ─────────────────────────────────────────────
# Playlists
# ─────────────────────────────────────────────

def save_playlists(playlists: list):
    conn = get_conn()
    if not conn:
        return False
    try:
        with conn.cursor() as cur:
            psycopg2.extras.execute_values(cur, """
                INSERT INTO playlists (playlist_id, title, thumb, video_count)
                VALUES %s
                ON CONFLICT (playlist_id) DO UPDATE
                    SET title=EXCLUDED.title, thumb=EXCLUDED.thumb,
                        video_count=EXCLUDED.video_count
            """, [(p['id'], p['title'], p.get('thumb',''),
                   int(p['count']) if str(p.get('count',0)).isdigit() else 0)
                  for p in playlists])
        return True
    except Exception as e:
        print(f'[DB] save_playlists error: {e}')
        return False

def load_playlists() -> list:
    conn = get_conn()
    if not conn:
        return []
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute('SELECT playlist_id,title,thumb,video_count FROM playlists')
            rows = cur.fetchall()
        return [{'id': r['playlist_id'], 'title': r['title'],
                 'thumb': r['thumb'], 'count': r['video_count']} for r in rows]
    except Exception as e:
        print(f'[DB] load_playlists error: {e}')
        return []

# ─────────────────────────────────────────────
# Custom Category Assignments & User Categories
# ─────────────────────────────────────────────

def save_custom_cats(cat_map: dict, user_cats: list) -> bool:
    """Persist the custom video→category map and user-created categories as JSON blobs."""
    conn = get_conn()
    if not conn:
        return False
    try:
        with conn.cursor() as cur:
            # Use a single-row settings table (upsert by key)
            cur.execute("""
                INSERT INTO site_settings (key, value) VALUES (%s, %s)
                ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value
            """, ('custom_cat_map', json.dumps(cat_map, ensure_ascii=False)))
            cur.execute("""
                INSERT INTO site_settings (key, value) VALUES (%s, %s)
                ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value
            """, ('user_cats', json.dumps(user_cats, ensure_ascii=False)))
        return True
    except Exception as e:
        print(f'[DB] save_custom_cats error: {e}')
        return False

def load_custom_cats() -> dict:
    """Load custom category map and user categories. Returns {'catMap':{}, 'userCats':[]}"""
    conn = get_conn()
    if not conn:
        return {'catMap': {}, 'userCats': []}
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT key, value FROM site_settings WHERE key IN ('custom_cat_map','user_cats')")
            rows = {r[0]: r[1] for r in cur.fetchall()}
        return {
            'catMap':    json.loads(rows.get('custom_cat_map', '{}')),
            'userCats':  json.loads(rows.get('user_cats', '[]')),
        }
    except Exception as e:
        print(f'[DB] load_custom_cats error: {e}')
        return {'catMap': {}, 'userCats': []}
