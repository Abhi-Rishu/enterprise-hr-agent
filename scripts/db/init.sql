\set ON_ERROR_STOP on

\getenv app_password APP_DB_PASSWORD

-- Enable vector search
CREATE EXTENSION IF NOT EXISTS vector;

-- Create a restricted application database role
CREATE ROLE workforceiq_app
    WITH LOGIN
    PASSWORD :'app_password'
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION
    NOBYPASSRLS;

-- Restrict default access
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

REVOKE CONNECT ON DATABASE workforceiq FROM PUBLIC;

-- Grant basic application access
GRANT CONNECT ON DATABASE workforceiq
TO workforceiq_app;

GRANT USAGE ON SCHEMA public
TO workforceiq_app;