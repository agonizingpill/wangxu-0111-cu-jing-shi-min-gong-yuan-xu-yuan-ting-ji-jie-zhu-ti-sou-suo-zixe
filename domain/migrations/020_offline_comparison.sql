CREATE TABLE visitor_checklists (
    code TEXT PRIMARY KEY,
    season TEXT NOT NULL CHECK(season IN ('spring','summer','autumn','winter')),
    title TEXT NOT NULL,
    seal TEXT UNIQUE
);
CREATE TABLE recorded_questions (
    checklist TEXT NOT NULL REFERENCES visitor_checklists(code),
    ref TEXT NOT NULL,
    phrase TEXT NOT NULL,
    intended_story TEXT REFERENCES pavilion_stories(code),
    expected_action TEXT NOT NULL CHECK(expected_action IN ('recommend','abstain')),
    CHECK((expected_action='recommend')=(intended_story IS NOT NULL)),
    PRIMARY KEY(checklist,ref)
);
CREATE TABLE contrast_runs (
    ref TEXT PRIMARY KEY,
    edition TEXT NOT NULL REFERENCES seasonal_editions(code),
    checklist TEXT NOT NULL REFERENCES visitor_checklists(code),
    edition_fingerprint TEXT NOT NULL CHECK(length(edition_fingerprint)=64),
    checklist_fingerprint TEXT NOT NULL CHECK(length(checklist_fingerprint)=64),
    access_revision INTEGER NOT NULL CHECK(access_revision>=0),
    lexical_hits INTEGER NOT NULL CHECK(lexical_hits>=0),
    weighted_hits INTEGER NOT NULL CHECK(weighted_hits>=0),
    lexical_mrr REAL NOT NULL CHECK(lexical_mrr BETWEEN 0 AND 1),
    weighted_mrr REAL NOT NULL CHECK(weighted_mrr BETWEEN 0 AND 1),
    unsafe_fallbacks INTEGER NOT NULL CHECK(unsafe_fallbacks>=0),
    results TEXT NOT NULL
);
