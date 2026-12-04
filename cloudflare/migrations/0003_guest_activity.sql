CREATE TABLE guest_activity (
  day TEXT NOT NULL,
  browser TEXT NOT NULL,
  attempted INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY(day, browser)
) WITHOUT ROWID;
