-- MLflow Database Setup
-- Creates the MLflow database for experiment tracking and model registry
-- MLflow will create its own tables on first connection
--
-- Note: PostgreSQL doesn't support CREATE DATABASE IF NOT EXISTS
-- This script will create the database. If it already exists, you'll get an error
-- which is safe to ignore, or recreate the PostgreSQL volume.

-- Create MLflow database
CREATE DATABASE mlflow;

-- Grant permissions to admin user
GRANT ALL PRIVILEGES ON DATABASE mlflow TO admin;

-- Note: MLflow will automatically create the following tables on first connection:
-- - experiments
-- - runs
-- - metrics
-- - params
-- - tags
-- - model_versions
-- - registered_models
-- etc.
