CREATE TABLE question_usage (
  member TEXT PRIMARY KEY REFERENCES members(id),
  questions INTEGER NOT NULL CHECK (questions BETWEEN 0 AND 5)
);
