CREATE TABLE members (
  id TEXT PRIMARY KEY, username TEXT NOT NULL UNIQUE, salt TEXT NOT NULL, password_hash TEXT NOT NULL
);
CREATE TABLE sessions (
  digest TEXT PRIMARY KEY, member TEXT NOT NULL REFERENCES members(id), expires INTEGER NOT NULL
);
CREATE INDEX sessions_expiry ON sessions(expires);
CREATE TABLE conversations (
  member TEXT NOT NULL REFERENCES members(id), id TEXT NOT NULL,
  revision INTEGER NOT NULL, updated INTEGER NOT NULL, payload TEXT NOT NULL,
  PRIMARY KEY(member, id)
);
CREATE INDEX conversations_recent ON conversations(member, updated DESC);
