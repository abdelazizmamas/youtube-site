-- Moroccan Futsal Website Database
-- Created independently from other databases

CREATE TABLE IF NOT EXISTS videos (
    video_id    VARCHAR(20)  PRIMARY KEY,
    title       TEXT         NOT NULL,
    thumb       TEXT,
    duration    VARCHAR(20),
    published   VARCHAR(100),
    views       VARCHAR(50),
    created_at  TIMESTAMP    DEFAULT NOW(),
    updated_at  TIMESTAMP    DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS favorites (
    id          SERIAL       PRIMARY KEY,
    video_id    VARCHAR(20)  NOT NULL UNIQUE,
    added_at    TIMESTAMP    DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS hidden_videos (
    id          SERIAL       PRIMARY KEY,
    video_id    VARCHAR(20)  NOT NULL UNIQUE,
    hidden_at   TIMESTAMP    DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS playlists (
    playlist_id VARCHAR(40)  PRIMARY KEY,
    title       TEXT         NOT NULL,
    thumb       TEXT,
    video_count INTEGER      DEFAULT 0,
    created_at  TIMESTAMP    DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS site_settings (
    key         VARCHAR(100) PRIMARY KEY,
    value       TEXT         NOT NULL DEFAULT '{}',
    updated_at  TIMESTAMP    DEFAULT NOW()
);

-- index for fast lookup
CREATE INDEX IF NOT EXISTS idx_videos_published ON videos(published DESC);
CREATE INDEX IF NOT EXISTS idx_favorites_video  ON favorites(video_id);
CREATE INDEX IF NOT EXISTS idx_hidden_video     ON hidden_videos(video_id);
