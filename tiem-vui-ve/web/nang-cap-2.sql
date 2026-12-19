-- Chay 1 lan neu da deploy truoc do: npx wrangler d1 execute tiem-vui-ve --remote --file=nang-cap-2.sql
ALTER TABLE videos ADD COLUMN info TEXT;
ALTER TABLE videos ADD COLUMN an_at INTEGER;
CREATE TABLE IF NOT EXISTS links (
  id TEXT PRIMARY KEY, url TEXT NOT NULL UNIQUE, status TEXT NOT NULL DEFAULT 'moi', error TEXT, video_id TEXT, created_at INTEGER NOT NULL
);
ALTER TABLE products ADD COLUMN result_key TEXT;
ALTER TABLE products ADD COLUMN caption TEXT;
ALTER TABLE products ADD COLUMN error TEXT;
ALTER TABLE products ADD COLUMN claimed_at INTEGER;
