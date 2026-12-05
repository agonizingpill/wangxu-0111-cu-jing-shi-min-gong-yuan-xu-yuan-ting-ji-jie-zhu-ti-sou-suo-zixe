CREATE TABLE pavilions (
    code TEXT PRIMARY KEY,
    park_district TEXT NOT NULL,
    name TEXT NOT NULL,
    path_hint TEXT NOT NULL
);
CREATE TABLE pavilion_access (
    revision INTEGER PRIMARY KEY,
    pavilion TEXT NOT NULL REFERENCES pavilions(code),
    permission TEXT NOT NULL CHECK(permission IN ('open','view_only','closed')),
    receipt TEXT NOT NULL UNIQUE,
    field_note TEXT NOT NULL,
    recorded_by TEXT NOT NULL
);
CREATE INDEX access_by_pavilion ON pavilion_access(pavilion,revision DESC);
CREATE TABLE story_sources (
    ref TEXT PRIMARY KEY,
    archive_desk TEXT NOT NULL,
    permission TEXT NOT NULL CHECK(permission IN ('excerpt','citation_only')),
    source_summary TEXT NOT NULL
);
CREATE TABLE pavilion_stories (
    code TEXT PRIMARY KEY,
    pavilion TEXT NOT NULL REFERENCES pavilions(code),
    title TEXT NOT NULL,
    synopsis TEXT NOT NULL,
    season TEXT NOT NULL CHECK(season IN ('spring','summer','autumn','winter')),
    topic TEXT NOT NULL CHECK(topic IN ('wish','garden','quiet','photo','shelter','festival')),
    source TEXT NOT NULL REFERENCES story_sources(ref),
    alternate_terms TEXT NOT NULL,
    editor TEXT NOT NULL
);
CREATE TABLE story_edits_review (
    story TEXT PRIMARY KEY REFERENCES pavilion_stories(code),
    state TEXT NOT NULL CHECK(state IN ('confirmed','declined')),
    ticket TEXT NOT NULL UNIQUE,
    review_note TEXT NOT NULL,
    signed_by TEXT NOT NULL
);
