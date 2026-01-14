-- MLflow Database Initialization
-- Creates the MLflow database if it does not already exist

SELECT 'CREATE DATABASE mlflow'
WHERE NOT EXISTS (
    SELECT 1
    FROM pg_database
    WHERE datname = 'mlflow'
)\gexec;

-- Grant privileges on the MLflow database to the Postgres user
GRANT ALL PRIVILEGES ON DATABASE mlflow TO CURRENT_USER;
