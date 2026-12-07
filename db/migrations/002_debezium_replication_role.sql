-- Least-privilege Debezium PostgreSQL role and dedicated publication.
\getenv cdc_db_user CDC_DB_USER
\getenv cdc_db_password CDC_DB_PASSWORD
\getenv cdc_publication_name CDC_PUBLICATION_NAME

SELECT format(
    'CREATE ROLE %I WITH NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT LOGIN REPLICATION NOBYPASSRLS PASSWORD %L',
    :'cdc_db_user', :'cdc_db_password'
)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'cdc_db_user')
\gexec

SELECT format(
    'ALTER ROLE %I WITH NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT LOGIN REPLICATION NOBYPASSRLS PASSWORD %L',
    :'cdc_db_user', :'cdc_db_password'
)
\gexec

SELECT format('GRANT CONNECT ON DATABASE %I TO %I', current_database(), :'cdc_db_user')
\gexec
GRANT USAGE ON SCHEMA public TO :"cdc_db_user";
GRANT SELECT ON TABLE
    public.tickets,
    public.technicians,
    public.technician_skills,
    public.skills,
    public.assignments,
    public.ticket_events,
    public.support_teams,
    public.data_sources
TO :"cdc_db_user";

SELECT format('CREATE PUBLICATION %I', :'cdc_publication_name')
WHERE NOT EXISTS (
    SELECT 1 FROM pg_publication WHERE pubname = :'cdc_publication_name'
)
\gexec
ALTER PUBLICATION :"cdc_publication_name" SET TABLE
    public.tickets,
    public.technicians,
    public.technician_skills,
    public.skills,
    public.assignments,
    public.ticket_events,
    public.support_teams,
    public.data_sources;
ALTER PUBLICATION :"cdc_publication_name" SET (publish = 'insert, update, delete');

INSERT INTO schema_migrations (version)
VALUES ('002_debezium_replication_role')
ON CONFLICT DO NOTHING;
