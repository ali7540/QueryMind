-- Idempotent role setup for local dev and fresh Postgres init.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_rw') THEN
        CREATE ROLE app_rw LOGIN PASSWORD 'app_pw';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'analyst_ro') THEN
        CREATE ROLE analyst_ro LOGIN PASSWORD 'ro_pw' NOSUPERUSER NOCREATEDB NOCREATEROLE;
    END IF;
END $$;

ALTER ROLE analyst_ro SET default_transaction_read_only = on;
ALTER ROLE analyst_ro SET statement_timeout = '5s';
ALTER ROLE analyst_ro CONNECTION LIMIT 10;

REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT CREATE ON DATABASE querymind TO app_rw;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.schemata WHERE schema_name = 'app') THEN
        REVOKE ALL ON SCHEMA app FROM analyst_ro;
        REVOKE ALL ON ALL TABLES IN SCHEMA app FROM analyst_ro;
        GRANT USAGE, CREATE ON SCHEMA app TO app_rw;
        GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA app TO app_rw;
        GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA app TO app_rw;
        ALTER DEFAULT PRIVILEGES IN SCHEMA app GRANT ALL ON TABLES TO app_rw;
        ALTER DEFAULT PRIVILEGES IN SCHEMA app GRANT ALL ON SEQUENCES TO app_rw;
    END IF;

    IF EXISTS (SELECT 1 FROM information_schema.schemata WHERE schema_name = 'olist') THEN
        GRANT USAGE ON SCHEMA olist TO analyst_ro;
        GRANT SELECT ON ALL TABLES IN SCHEMA olist TO analyst_ro;
    END IF;
END $$;
