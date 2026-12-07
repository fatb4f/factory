CREATE TABLE IF NOT EXISTS accounts (
  username TEXT PRIMARY KEY, salt TEXT NOT NULL, verifier TEXT NOT NULL,
  change_required INTEGER NOT NULL DEFAULT 1, activation_expires INTEGER NOT NULL,
  window_start INTEGER NOT NULL DEFAULT 0, attempts INTEGER NOT NULL DEFAULT 0,
  session_hash TEXT UNIQUE, session_expires INTEGER NOT NULL DEFAULT 0
);
