CREATE TABLE member_aliases (
  number INTEGER PRIMARY KEY AUTOINCREMENT,
  member TEXT NOT NULL UNIQUE REFERENCES members(id) ON DELETE CASCADE
);
INSERT INTO member_aliases(member) SELECT id FROM members ORDER BY rowid;
CREATE TRIGGER assign_member_alias AFTER INSERT ON members BEGIN
  INSERT INTO member_aliases(member) VALUES (NEW.id);
END;
CREATE TABLE availability (
  id INTEGER PRIMARY KEY CHECK(id=1),
  checked INTEGER NOT NULL, state TEXT NOT NULL, notified TEXT NOT NULL, detail TEXT NOT NULL
);
