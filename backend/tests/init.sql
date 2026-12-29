-- Executed only by the PostgreSQL entrypoint on a fresh tmpfs cluster.
\getenv runner_password TREK_TEST_RUN
CREATE EXTENSION vector;
CREATE ROLE trek_runner LOGIN PASSWORD :'runner_password';
GRANT CREATE ON SCHEMA public TO trek_runner;
-- The bootstrap superuser no longer needs password access after initialization.
ALTER ROLE postgres PASSWORD NULL;
