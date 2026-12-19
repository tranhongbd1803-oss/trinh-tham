CREATE TABLE IF NOT EXISTS videos (
  id TEXT PRIMARY KEY, title TEXT, source_url TEXT, r2_key TEXT NOT NULL,
  size INTEGER, created_at INTEGER NOT NULL, info TEXT, an_at INTEGER
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_videos_src ON videos(source_url) WHERE source_url IS NOT NULL AND source_url != '';
CREATE TABLE IF NOT EXISTS products (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'nhap', created_at INTEGER NOT NULL,
  result_key TEXT, caption TEXT, error TEXT, claimed_at INTEGER
);
CREATE TABLE IF NOT EXISTS items (
  product_id TEXT NOT NULL, video_id TEXT NOT NULL, pos INTEGER NOT NULL,
  PRIMARY KEY (product_id, video_id)
);
CREATE TABLE IF NOT EXISTS links (
  id TEXT PRIMARY KEY, url TEXT NOT NULL UNIQUE, status TEXT NOT NULL DEFAULT 'moi', error TEXT, video_id TEXT, created_at INTEGER NOT NULL
);
