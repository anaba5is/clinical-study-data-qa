CREATE TABLE participants (
    source_record INTEGER NOT NULL,
    participant_id TEXT PRIMARY KEY,
    baseline_raw TEXT NOT NULL,
    baseline_date TEXT
);

CREATE TABLE visits (
    source_record INTEGER NOT NULL,
    visit_id TEXT PRIMARY KEY,
    participant_id TEXT NOT NULL,
    visit_code TEXT NOT NULL,
    visit_raw TEXT NOT NULL,
    visit_date TEXT
);

CREATE INDEX visits_participant_code ON visits (participant_id, visit_code);

CREATE TABLE visit_windows (
    visit_code TEXT PRIMARY KEY,
    min_days INTEGER NOT NULL,
    max_days INTEGER NOT NULL
);

INSERT INTO visit_windows VALUES ('D14', 11, 17), ('D30', 25, 35);
