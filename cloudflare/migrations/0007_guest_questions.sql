CREATE TABLE guest_questions (
    browser TEXT PRIMARY KEY,
    reservation TEXT NOT NULL,
    retry_after INTEGER
);
