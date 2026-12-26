-- Rebuilt from data/clean by load.py. The comments are read by people now and by the AI agent in stage 4.
CREATE EXTENSION IF NOT EXISTS vector;
DROP TABLE IF EXISTS recall_vehicles, recalls, complaints, mileage, disengagements, crashes;

CREATE TABLE crashes (
    report_id text PRIMARY KEY,
    report_version int NOT NULL,
    other_report_ids text,
    source_file text NOT NULL,
    company text NOT NULL,
    reporting_entity text NOT NULL,
    operating_entity text,
    make text NOT NULL,
    model text,
    model_year int,
    odometer_miles int,
    operator_type text NOT NULL,
    system_engaged text NOT NULL CHECK (system_engaged IN ('ADS', 'ADAS', 'Unknown')),
    engagement_status text,
    within_design_domain text,
    incident_month date,
    incident_time text,
    city text,
    state text,
    roadway_type text,
    roadway_conditions text,
    lighting text,
    weather text,
    speed_limit_mph int,
    speed_mph int,
    crash_with text,
    injury_severity text NOT NULL,
    vehicle_movement text,
    other_movement text,
    airbag_deployed text,
    towed text,
    vehicle_contact_area text,
    other_contact_area text,
    narrative_status text NOT NULL CHECK (narrative_status IN ('readable', 'partial', 'redacted', 'missing')),
    narrative text,
    nhtsa_make text,
    nhtsa_model text
);
COMMENT ON TABLE crashes IS 'NHTSA crash reports, one row per crash, incidents to November 2026. Cite report_id. Counts are not rates: NHTSA publishes no miles driven.';
COMMENT ON COLUMN crashes.company IS 'Company that filed the report. For ADS crashes, join to recalls.company.';
COMMENT ON COLUMN crashes.odometer_miles IS 'Reading on that one car. NOT miles driven by a fleet. Never use it for a crash rate.';
COMMENT ON COLUMN crashes.system_engaged IS 'ADS = the car drives itself. ADAS = driver assistance, a person must supervise.';
COMMENT ON COLUMN crashes.engagement_status IS 'Only on reports since June 2025. Exclude ''Verified Not Engaged'' when asking about crashes with the system on.';
COMMENT ON COLUMN crashes.incident_month IS 'First day of the month. NHTSA hides the exact day.';
COMMENT ON COLUMN crashes.lighting IS 'Only on reports before June 2025.';
COMMENT ON COLUMN crashes.speed_limit_mph IS 'Only on reports before June 2025.';
COMMENT ON COLUMN crashes.injury_severity IS 'Fatality, Serious, Moderate, Minor, No injuries reported or Unknown. More than half are Unknown.';
COMMENT ON COLUMN crashes.narrative_status IS 'redacted means the company withheld the text. It does not mean nothing happened.';
COMMENT ON COLUMN crashes.nhtsa_make IS 'Join nhtsa_make, nhtsa_model and model_year to complaints or recall_vehicles. Blank for ADS crashes on purpose: robotaxis must not inherit private owners'' complaints.';

CREATE TABLE disengagements (
    row_id text PRIMARY KEY,
    report_year int NOT NULL,
    permit_type text NOT NULL,
    company text NOT NULL,
    filed_name text NOT NULL,
    permit_number text NOT NULL,
    vin text,
    event_date date,
    driver_present text,
    initiated_by text NOT NULL,
    location_type text NOT NULL,
    description text NOT NULL
);
COMMENT ON TABLE disengagements IS 'California DMV test disengagements, report years 2020 to 2024. A disengagement is not a crash. Cite row_id, which is our file and row number because the DMV gives no ID. Identical rows are separate real events.';
COMMENT ON COLUMN disengagements.report_year IS 'Runs December to November. permit_type first_time can cover almost two years.';

CREATE TABLE mileage (
    row_id text PRIMARY KEY,
    report_year int NOT NULL,
    permit_type text NOT NULL,
    company text NOT NULL,
    filed_name text NOT NULL,
    permit_number text NOT NULL,
    vin text,
    disengagements int NOT NULL,
    miles numeric NOT NULL
);
COMMENT ON TABLE mileage IS 'California DMV autonomous test miles, one row per vehicle per report year. Cite row_id. The only mileage in this database. Rate = sum(disengagements) / sum(miles). Never divide crashes by these miles.';

CREATE TABLE complaints (
    complaint_id text PRIMARY KEY,
    make text NOT NULL,
    model text NOT NULL,
    model_year int NOT NULL,
    incident_date date,
    received_date date NOT NULL,
    state text,
    crash_claimed boolean NOT NULL,
    injuries_claimed int NOT NULL,
    deaths_claimed int NOT NULL,
    components text NOT NULL,
    description text NOT NULL
);
CREATE INDEX ON complaints (make, model, model_year);
COMMENT ON TABLE complaints IS 'NHTSA owner complaints about driver assistance, for vehicles in the crash data. UNVERIFIED statements by owners. Cite complaint_id. Never say a complaint explains a crash and never rank models by complaint counts.';

CREATE TABLE recalls (
    recall_id text PRIMARY KEY,
    recall_type text NOT NULL CHECK (recall_type IN ('Driver assistance', 'Self-driving software')),
    company text NOT NULL,
    received_date date NOT NULL,
    units_affected int,
    components text NOT NULL,
    defect text NOT NULL,
    consequence text,
    remedy text
);
COMMENT ON TABLE recalls IS 'NHTSA recalls for driver-assistance or self-driving defects, one row per recall. Cite recall_id. Self-driving recalls link to ADS crashes by company; others link through recall_vehicles.';

CREATE TABLE recall_vehicles (
    recall_id text NOT NULL REFERENCES recalls,
    make text NOT NULL,
    model text NOT NULL,
    model_year int NOT NULL,
    PRIMARY KEY (recall_id, make, model, model_year)
);
COMMENT ON TABLE recall_vehicles IS 'Which vehicles in the crash data each recall covers. A recall for a model does not mean every such car was affected.';

-- ---------- text search ----------
-- One row per report that has text. load.py fills it from the tables above.
DROP TABLE IF EXISTS documents, word_counts;
CREATE TABLE documents (
    doc_id text PRIMARY KEY,
    source text NOT NULL,
    title text NOT NULL,
    body text NOT NULL,
    report_count int NOT NULL,
    text_hash text NOT NULL GENERATED ALWAYS AS (md5(title || E'\n' || body)) STORED,
    words tsvector NOT NULL GENERATED ALWAYS AS (to_tsvector('english', title || ' ' || body)) STORED
);
CREATE INDEX ON documents USING gin (words);
COMMENT ON TABLE documents IS 'Report text for search. doc_id is the ID to cite. For disengagements, identical descriptions from one company share a row: doc_id is the first and report_count says how many.';

-- How many documents contain each word, so keyword search can give rare words more weight.
CREATE TABLE word_counts (word text PRIMARY KEY, reports int NOT NULL);

-- Kept when the other tables are rebuilt, so unchanged text is never embedded twice.
CREATE TABLE IF NOT EXISTS embeddings (
    model text NOT NULL,
    text_hash text NOT NULL,
    embedding vector(768) NOT NULL,
    PRIMARY KEY (model, text_hash)
);
-- Vectors are just over Postgres's 2 KB limit for keeping values in the row. PLAIN keeps them there, so scans stay fast.
ALTER TABLE embeddings ALTER COLUMN embedding SET STORAGE PLAIN;
