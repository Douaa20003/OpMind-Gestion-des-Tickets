-- Initial operational schema. Add a new numbered migration for future changes.
BEGIN;

CREATE TABLE IF NOT EXISTS schema_migrations (
    version text PRIMARY KEY,
    applied_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS data_sources (
    source_id uuid PRIMARY KEY,
    source_name text NOT NULL UNIQUE,
    source_type text NOT NULL,
    source_url text,
    source_version text NOT NULL,
    license text,
    checksum text,
    schema_version text NOT NULL DEFAULT '1.0',
    data_origin text NOT NULL CHECK (data_origin IN ('observed', 'synthetic')),
    registered_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tickets (
    ticket_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id uuid NOT NULL REFERENCES data_sources(source_id),
    source_entity text NOT NULL DEFAULT 'ticket',
    external_id text,
    source_version text NOT NULL DEFAULT '1',
    title text,
    description text,
    category_source text,
    category_standard text,
    priority_source text,
    priority text CHECK (priority IS NULL OR priority IN ('P1', 'P2', 'P3', 'P4')),
    status_source text,
    status text NOT NULL DEFAULT 'new'
        CHECK (status IN ('new', 'open', 'in_progress', 'pending', 'resolved', 'closed', 'cancelled')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    resolved_at timestamptz,
    closed_at timestamptz,
    data_origin text NOT NULL CHECK (data_origin IN ('observed', 'synthetic')),
    is_synthetic boolean GENERATED ALWAYS AS (data_origin = 'synthetic') STORED,
    attributes_source jsonb NOT NULL DEFAULT '{}'::jsonb,
    CHECK (resolved_at IS NULL OR resolved_at >= created_at),
    CHECK (closed_at IS NULL OR closed_at >= created_at)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_tickets_source_external
    ON tickets (source_id, source_entity, external_id, source_version)
    WHERE external_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_tickets_status_priority_created
    ON tickets (status, priority, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_tickets_source_id ON tickets (source_id);

CREATE TABLE IF NOT EXISTS support_teams (
    team_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id uuid REFERENCES data_sources(source_id),
    external_id text,
    name text NOT NULL,
    data_origin text NOT NULL DEFAULT 'observed' CHECK (data_origin IN ('observed', 'synthetic')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_support_teams_source_external
    ON support_teams (source_id, external_id) WHERE external_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS technicians (
    technician_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id uuid NOT NULL REFERENCES data_sources(source_id),
    external_id text,
    name text,
    email text,
    team_id uuid REFERENCES support_teams(team_id) ON DELETE SET NULL,
    availability_status text CHECK (availability_status IS NULL OR availability_status IN
        ('available', 'busy', 'unavailable', 'unknown')),
    current_workload numeric(8,2) CHECK (current_workload IS NULL OR current_workload >= 0),
    observed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    data_origin text NOT NULL CHECK (data_origin IN ('observed', 'synthetic')),
    is_synthetic boolean GENERATED ALWAYS AS (data_origin = 'synthetic') STORED
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_technicians_source_external
    ON technicians (source_id, external_id) WHERE external_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_technicians_email_ci
    ON technicians (lower(email)) WHERE email IS NOT NULL;

CREATE TABLE IF NOT EXISTS skills (
    skill_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL UNIQUE,
    description text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS technician_skills (
    technician_skill_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    technician_id uuid NOT NULL REFERENCES technicians(technician_id) ON DELETE CASCADE,
    skill_id uuid NOT NULL REFERENCES skills(skill_id) ON DELETE RESTRICT,
    proficiency_level text,
    valid_from timestamptz,
    valid_to timestamptz,
    source_id uuid REFERENCES data_sources(source_id),
    data_origin text NOT NULL DEFAULT 'observed' CHECK (data_origin IN ('observed', 'synthetic')),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_technician_skill_effective
    ON technician_skills (technician_id, skill_id, valid_from) WHERE valid_from IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_technician_skill_undated
    ON technician_skills (technician_id, skill_id) WHERE valid_from IS NULL;

CREATE TABLE IF NOT EXISTS assignments (
    assignment_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    ticket_id uuid NOT NULL REFERENCES tickets(ticket_id) ON DELETE RESTRICT,
    technician_id uuid REFERENCES technicians(technician_id) ON DELETE RESTRICT,
    team_id uuid REFERENCES support_teams(team_id) ON DELETE RESTRICT,
    source_id uuid NOT NULL REFERENCES data_sources(source_id),
    source_assignment_id text,
    assigned_at timestamptz,
    valid_from timestamptz,
    valid_to timestamptz,
    assignment_status text NOT NULL DEFAULT 'proposed'
        CHECK (assignment_status IN ('proposed', 'assigned', 'validated', 'rejected', 'cancelled', 'completed')),
    compatibility_score numeric(6,5)
        CHECK (compatibility_score IS NULL OR compatibility_score BETWEEN 0 AND 1),
    score_factors jsonb,
    decision_actor text,
    decision_at timestamptz,
    data_origin text NOT NULL CHECK (data_origin IN ('observed', 'synthetic')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (technician_id IS NOT NULL OR team_id IS NOT NULL OR assignment_status IN ('proposed', 'rejected', 'cancelled')),
    CHECK (valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from)
);
CREATE INDEX IF NOT EXISTS ix_assignments_ticket_time ON assignments (ticket_id, assigned_at DESC);
CREATE INDEX IF NOT EXISTS ix_assignments_technician_status ON assignments (technician_id, assignment_status);

CREATE TABLE IF NOT EXISTS ticket_events (
    event_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    ticket_id uuid REFERENCES tickets(ticket_id) ON DELETE RESTRICT,
    source_id uuid NOT NULL REFERENCES data_sources(source_id),
    source_entity text NOT NULL,
    source_record_key text,
    source_version text NOT NULL,
    event_type text NOT NULL,
    operation text CHECK (operation IS NULL OR operation IN ('create', 'update', 'delete', 'snapshot', 'unknown')),
    old_value jsonb,
    new_value jsonb,
    event_timestamp timestamptz,
    ingestion_timestamp timestamptz NOT NULL DEFAULT now(),
    payload jsonb NOT NULL DEFAULT '{}'::jsonb,
    source_partition integer CHECK (source_partition IS NULL OR source_partition >= 0),
    source_offset bigint CHECK (source_offset IS NULL OR source_offset >= 0),
    data_origin text NOT NULL CHECK (data_origin IN ('observed', 'synthetic')),
    is_synthetic boolean GENERATED ALWAYS AS (data_origin = 'synthetic') STORED
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_ticket_events_source_locator
    ON ticket_events (source_id, source_entity, source_record_key, source_version)
    WHERE source_record_key IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_ticket_events_ticket_time
    ON ticket_events (ticket_id, event_timestamp DESC);
CREATE INDEX IF NOT EXISTS ix_ticket_events_source_time
    ON ticket_events (source_id, ingestion_timestamp DESC);

CREATE OR REPLACE FUNCTION reject_ticket_event_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'ticket_events is append-only; insert a correcting event instead';
END;
$$;
DROP TRIGGER IF EXISTS ticket_events_append_only ON ticket_events;
CREATE TRIGGER ticket_events_append_only
    BEFORE UPDATE OR DELETE ON ticket_events
    FOR EACH ROW EXECUTE FUNCTION reject_ticket_event_mutation();

CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$;
DROP TRIGGER IF EXISTS tickets_set_updated_at ON tickets;
CREATE TRIGGER tickets_set_updated_at BEFORE UPDATE ON tickets
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS technicians_set_updated_at ON technicians;
CREATE TRIGGER technicians_set_updated_at BEFORE UPDATE ON technicians
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS assignments_set_updated_at ON assignments;
CREATE TRIGGER assignments_set_updated_at BEFORE UPDATE ON assignments
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

INSERT INTO schema_migrations (version) VALUES ('001_operational_schema') ON CONFLICT DO NOTHING;
COMMIT;
