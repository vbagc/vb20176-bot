-- ============================================================
-- VB20176 — 9M Maintenance Bot — Supabase Schema
-- Trainset: VB 20176 (Rake 42) | Depot: AGC | Railway: NCR
-- Run this FIRST in Supabase SQL Editor
-- ============================================================

-- Enable UUID extension (Supabase has it by default)
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";


-- ============================================================
-- TABLE 1: coach_master
-- 16 coaches of VB20176
-- ============================================================
CREATE TABLE IF NOT EXISTS coach_master (
    coach_no        VARCHAR(4)  PRIMARY KEY,     -- C1, C2, E1, E2 etc.
    coach_type      VARCHAR(10) NOT NULL,         -- DTC, MC1, TC, MC2, NDTC
    six_digit_no    VARCHAR(10) NOT NULL,         -- 233002 etc.
    position_no     INTEGER     NOT NULL,         -- 1 to 16 (physical order in rake)
    has_pantograph  BOOLEAN     DEFAULT FALSE,
    notes           TEXT
);

COMMENT ON TABLE coach_master IS 'Master list of all 16 coaches in VB20176 rake';
COMMENT ON COLUMN coach_master.coach_no IS 'Commercial coach number: C1-C14, E1, E2';


-- ============================================================
-- TABLE 2: schedule_sections
-- Parent sections from both schedules
-- ============================================================
CREATE TABLE IF NOT EXISTS schedule_sections (
    section_id      SERIAL      PRIMARY KEY,
    schedule_type   VARCHAR(20) NOT NULL,         -- 'electrical' | 'mechanical'
    section_no      VARCHAR(20) NOT NULL,         -- '1', '6', '33A' etc.
    section_name    TEXT        NOT NULL,
    system_oem      VARCHAR(100),                 -- corrected OEM name
    eligible_coaches TEXT[]     NOT NULL DEFAULT '{}',
    eligible_types  TEXT[]      NOT NULL DEFAULT '{}',
    UNIQUE(schedule_type, section_no)
);

COMMENT ON TABLE schedule_sections IS '44 electrical + 9 mechanical parent sections';
COMMENT ON COLUMN schedule_sections.system_oem IS 'Corrected OEM — overrides Excel text if wrong (e.g. Sidwal not Amit Engineers)';


-- ============================================================
-- TABLE 3: activities  (CORE TABLE — 1041 rows)
-- Every TASK row from both Excel files
-- ============================================================
CREATE TABLE IF NOT EXISTS activities (
    activity_id             SERIAL      PRIMARY KEY,
    schedule_type           VARCHAR(20) NOT NULL,        -- 'electrical' | 'mechanical'
    section_id              INTEGER     REFERENCES schedule_sections(section_id),
    item_no                 VARCHAR(30),                 -- original item no from Excel col A/B
    activity_description    TEXT        NOT NULL,
    remarks_notes           TEXT,
    activity_type           VARCHAR(20) NOT NULL DEFAULT 'boolean',
    -- 'boolean'     → simple done/not-done
    -- 'measurement' → numeric value required (Number input type)
    -- 'pass_fail'   → Pass/Fail buttons

    value_required          BOOLEAN     DEFAULT FALSE,
    form_title              TEXT,                        -- Mini App form heading
    input_type              VARCHAR(20),                 -- 'Number' | 'Pass-Fail' | NULL
    unit                    VARCHAR(30),                 -- mm, %, Nm, bar, sec ...
    min_value               DECIMAL(12,4),
    max_value               DECIMAL(12,4),
    condemn_limit           DECIMAL(12,4),
    measurement_parameters  JSONB,
    -- For multi-param activities (E-27, M-107):
    -- [{"param":"pH","unit":"pH","min":7.2,"max":9.0},
    --  {"param":"TDS","unit":"ppm","min":null,"max":1900},
    --  {"param":"Glycol","unit":"%","min":null,"max":null}]

    eligible_coaches        TEXT[]      NOT NULL DEFAULT '{}',
    eligible_coach_types    TEXT[]      NOT NULL DEFAULT '{}',
    basic_units             TEXT[]      NOT NULL DEFAULT '{}',
    sequence_no             INTEGER,                     -- original row order
    form_spec               TEXT,                        -- AI instructions from Excel
    is_active               BOOLEAN     DEFAULT TRUE
);

CREATE INDEX idx_activities_schedule_type   ON activities(schedule_type);
CREATE INDEX idx_activities_section_id      ON activities(section_id);
CREATE INDEX idx_activities_value_required  ON activities(value_required) WHERE value_required = TRUE;
CREATE INDEX idx_activities_eligible_coaches ON activities USING GIN(eligible_coaches);
CREATE INDEX idx_activities_activity_type   ON activities(activity_type);

COMMENT ON TABLE activities IS '1041 total TASK rows — 674 electrical + 367 mechanical';
COMMENT ON COLUMN activities.measurement_parameters IS 'JSONB array for multi-param tasks like Coolant Analysis (pH+TDS+Glycol) and Brake Pressures (MR+BP+BC-AR)';


-- ============================================================
-- TABLE 4: workers
-- SSE/JE staff who use the bot
-- ============================================================
CREATE TABLE IF NOT EXISTS workers (
    worker_id       SERIAL      PRIMARY KEY,
    telegram_id     BIGINT      UNIQUE NOT NULL,
    name            VARCHAR(100) NOT NULL,
    designation     VARCHAR(20) NOT NULL,           -- 'SSE' | 'JE' | 'Tech'
    assigned_coaches TEXT[]     DEFAULT '{}',       -- optional assignment
    is_active       BOOLEAN     DEFAULT TRUE,
    registered_at   TIMESTAMPTZ DEFAULT NOW()
);

COMMENT ON TABLE workers IS 'Bot users — SSE/JE staff at AGC depot';


-- ============================================================
-- TABLE 5: work_sessions
-- Conversation state — resumes across messages
-- ============================================================
CREATE TABLE IF NOT EXISTS work_sessions (
    session_id      SERIAL      PRIMARY KEY,
    worker_id       INTEGER     REFERENCES workers(worker_id),
    telegram_id     BIGINT      NOT NULL,
    started_at      TIMESTAMPTZ DEFAULT NOW(),
    last_active     TIMESTAMPTZ DEFAULT NOW(),
    session_state   JSONB       DEFAULT '{}',
    -- Example session_state:
    -- {
    --   "current_flow": "measurement_collection",
    --   "activity_id": 42,
    --   "pending_coaches": ["C9","C10"],
    --   "completed_coaches": ["C1","C2"],
    --   "collected_values": {"C1": 9.8, "C2": 10.1},
    --   "workers": ["Ramesh Kumar","Suresh"],
    --   "work_date": "2026-06-15",
    --   "pending_question": "remaining_coaches_values"
    -- }
    is_active       BOOLEAN     DEFAULT TRUE
);

CREATE INDEX idx_work_sessions_telegram_id ON work_sessions(telegram_id);
CREATE INDEX idx_work_sessions_active      ON work_sessions(telegram_id, is_active) WHERE is_active = TRUE;

COMMENT ON TABLE work_sessions IS 'Per-user conversation context — persists across messages, resumes after interruption';


-- ============================================================
-- TABLE 6: work_log  (MAIN RECORDS TABLE)
-- One row per activity per coach per date
-- ============================================================
CREATE TABLE IF NOT EXISTS work_log (
    log_id              SERIAL      PRIMARY KEY,
    activity_id         INTEGER     NOT NULL REFERENCES activities(activity_id),
    coach_no            VARCHAR(4)  NOT NULL REFERENCES coach_master(coach_no),
    worker_ids          INTEGER[]   DEFAULT '{}',
    worker_names        TEXT[]      DEFAULT '{}',       -- names as spoken by SSE
    status              VARCHAR(20) NOT NULL,
    -- 'done' | 'partial' | 'skipped' | 'issue'

    work_date           DATE        NOT NULL,           -- date work actually done
    logged_at           TIMESTAMPTZ DEFAULT NOW(),      -- when logged in bot

    -- Measurement fields
    measured_value      DECIMAL(12,4),                  -- single numeric measurement
    measurement_data    JSONB,
    -- For multi-param: [{"param":"pH","value":8.1,"unit":"pH","pass":true}, ...]
    -- For nested (ERCU brushes): [{"component":"ERCU-1","sub":"Brush-1","value":45,"unit":"mm","pass":true}, ...]

    pass_fail           BOOLEAN,                        -- TRUE=Pass, FALSE=Fail
    is_flagged          BOOLEAN     DEFAULT FALSE,      -- out of range or issue
    flag_reason         TEXT,
    abnormality_noted   TEXT,
    photo_urls          TEXT[]      DEFAULT '{}',       -- Supabase Storage URLs
    telegram_file_ids   TEXT[]      DEFAULT '{}',       -- Telegram file IDs (backup)
    remarks             TEXT,
    session_id          INTEGER     REFERENCES work_sessions(session_id),

    UNIQUE(activity_id, coach_no, work_date)
    -- Prevents duplicate entries — bot warns if SSE tries to log same activity twice same day
);

CREATE INDEX idx_work_log_activity_id  ON work_log(activity_id);
CREATE INDEX idx_work_log_coach_no     ON work_log(coach_no);
CREATE INDEX idx_work_log_work_date    ON work_log(work_date);
CREATE INDEX idx_work_log_is_flagged   ON work_log(is_flagged) WHERE is_flagged = TRUE;
CREATE INDEX idx_work_log_status       ON work_log(status);

COMMENT ON TABLE work_log IS 'Main records table — one row per activity per coach per date';
COMMENT ON COLUMN work_log.measurement_data IS 'JSONB for multi-param OR nested component readings (e.g. ERCU Carbon Brushes)';


-- ============================================================
-- TABLE 7: coach_progress
-- Maintained summary — updated after each work_log insert
-- ============================================================
CREATE TABLE IF NOT EXISTS coach_progress (
    coach_no            VARCHAR(4)  PRIMARY KEY REFERENCES coach_master(coach_no),
    total_activities    INTEGER     DEFAULT 0,
    completed           INTEGER     DEFAULT 0,
    pending             INTEGER     DEFAULT 0,
    flagged             INTEGER     DEFAULT 0,
    completion_pct      DECIMAL(5,2) DEFAULT 0.00,
    last_updated        TIMESTAMPTZ DEFAULT NOW()
);

COMMENT ON TABLE coach_progress IS 'Live progress summary per coach — updated by trigger or bot after each log insert';


-- ============================================================
-- FUNCTION: update_coach_progress
-- Call after every work_log insert/update
-- ============================================================
CREATE OR REPLACE FUNCTION refresh_coach_progress(p_coach_no VARCHAR)
RETURNS VOID AS $$
DECLARE
    v_total     INTEGER;
    v_completed INTEGER;
    v_flagged   INTEGER;
BEGIN
    -- Total eligible activities for this coach
    SELECT COUNT(*) INTO v_total
    FROM activities
    WHERE p_coach_no = ANY(eligible_coaches) AND is_active = TRUE;

    -- Completed (status = 'done') for this coach
    SELECT COUNT(*) INTO v_completed
    FROM work_log
    WHERE coach_no = p_coach_no AND status = 'done';

    -- Flagged entries for this coach
    SELECT COUNT(*) INTO v_flagged
    FROM work_log
    WHERE coach_no = p_coach_no AND is_flagged = TRUE;

    INSERT INTO coach_progress (coach_no, total_activities, completed, pending, flagged, completion_pct, last_updated)
    VALUES (
        p_coach_no,
        v_total,
        v_completed,
        v_total - v_completed,
        v_flagged,
        CASE WHEN v_total > 0 THEN ROUND((v_completed::DECIMAL / v_total) * 100, 2) ELSE 0 END,
        NOW()
    )
    ON CONFLICT (coach_no) DO UPDATE SET
        total_activities = EXCLUDED.total_activities,
        completed        = EXCLUDED.completed,
        pending          = EXCLUDED.pending,
        flagged          = EXCLUDED.flagged,
        completion_pct   = EXCLUDED.completion_pct,
        last_updated     = NOW();
END;
$$ LANGUAGE plpgsql;


-- ============================================================
-- ROW LEVEL SECURITY (RLS)
-- ============================================================

-- Enable RLS on sensitive tables
ALTER TABLE workers      ENABLE ROW LEVEL SECURITY;
ALTER TABLE work_log     ENABLE ROW LEVEL SECURITY;
ALTER TABLE work_sessions ENABLE ROW LEVEL SECURITY;

-- Service role (bot backend) can do everything — no restriction needed
-- anon role (Mini App public read) — only needs to read activities + coach_master

-- Public read for Mini App (fetches activity details + coach list)
CREATE POLICY "Mini App can read activities"
    ON activities FOR SELECT TO anon USING (true);

CREATE POLICY "Mini App can read coach_master"
    ON coach_master FOR SELECT TO anon USING (true);

CREATE POLICY "Mini App can read schedule_sections"
    ON schedule_sections FOR SELECT TO anon USING (true);

-- work_log, workers, work_sessions — service role only (bot uses service key)
CREATE POLICY "Service role full access to work_log"
    ON work_log FOR ALL TO service_role USING (true);

CREATE POLICY "Service role full access to workers"
    ON workers FOR ALL TO service_role USING (true);

CREATE POLICY "Service role full access to work_sessions"
    ON work_sessions FOR ALL TO service_role USING (true);


-- ============================================================
-- STORAGE BUCKET
-- Run in Supabase Dashboard → Storage → New Bucket
-- OR via this SQL:
-- ============================================================
-- INSERT INTO storage.buckets (id, name, public)
-- VALUES ('maintenance-photos', 'maintenance-photos', false);
--
-- Path structure: vb20176/{coach_no}/{activity_id}/{timestamp}_{filename}.jpg
-- Example:        vb20176/C4/123/20260615_153042_panto_check.jpg


-- ============================================================
-- DONE — Schema created
-- Next: Run 02_seed_coach_master.sql
-- ============================================================
