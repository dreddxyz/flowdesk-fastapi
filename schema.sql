CREATE TABLE IF NOT EXISTS boards (
    workspace TEXT PRIMARY KEY,
    changes TEXT NOT NULL,
    expires_at INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS boards_expiry ON boards (expires_at);

-- Reads ignore expired boards even when nobody has written since expiry.
CREATE TRIGGER IF NOT EXISTS purge_old_boards AFTER INSERT ON boards
BEGIN
    DELETE FROM boards WHERE expires_at <= unixepoch();
END;
