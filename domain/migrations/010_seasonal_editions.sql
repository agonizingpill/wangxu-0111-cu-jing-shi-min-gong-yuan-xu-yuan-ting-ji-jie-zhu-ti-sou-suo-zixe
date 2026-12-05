CREATE TABLE seasonal_editions (
    code TEXT PRIMARY KEY,
    season TEXT NOT NULL CHECK(season IN ('spring','summer','autumn','winter')),
    predecessor TEXT REFERENCES seasonal_editions(code),
    state TEXT NOT NULL CHECK(state IN ('draft','current','previous')),
    marker TEXT UNIQUE,
    seal_fingerprint TEXT,
    signed_benchmark TEXT UNIQUE,
    CHECK((state='draft')=(seal_fingerprint IS NULL))
);
CREATE UNIQUE INDEX current_issue_per_season ON seasonal_editions(season) WHERE state='current';
CREATE TABLE edition_selections (
    edition TEXT NOT NULL REFERENCES seasonal_editions(code),
    story TEXT NOT NULL REFERENCES pavilion_stories(code),
    fallback INTEGER NOT NULL CHECK(fallback IN (0,1)),
    PRIMARY KEY(edition,story)
);
