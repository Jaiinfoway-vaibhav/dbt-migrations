"""MLflow configuration and initialization for IntelliBooksStudio."""

import os
import logging
from typing import Optional
from pathlib import Path
from dotenv import load_dotenv

# Load .env file from project root before reading environment variables
env_path = Path(__file__).parent.parent.parent.parent / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    # Try loading from current directory or parent directories
    load_dotenv()

logger = logging.getLogger(__name__)

# Global state
_mlflow_initialized = False
_mlflow_enabled = False


def init_mlflow(
    tracking_uri: Optional[str] = None,
    experiment_name: Optional[str] = None,
    artifact_root: Optional[str] = None,
) -> bool:
    """
    Initialize MLflow tracking for the application.

    Args:
        tracking_uri: MLflow tracking URI (default: from env or 'http://localhost:5000')
        experiment_name: MLflow experiment name (default: from env or 'intellibooks-agents')
        artifact_root: Artifact storage root (default: from env or './mlflow_artifacts')

    Returns:
        True if initialization succeeded, False otherwise
    """
    global _mlflow_initialized, _mlflow_enabled

    if _mlflow_initialized:
        logger.debug("MLflow already initialized")
        return _mlflow_enabled

    _mlflow_initialized = True

    # Check if MLflow is enabled
    mlflow_enabled_env = os.getenv("MLFLOW_ENABLED", "false").lower()
    if mlflow_enabled_env not in ("true", "1", "yes"):
        logger.info("MLflow disabled (MLFLOW_ENABLED != true)")
        _mlflow_enabled = False
        return False

    try:
        import mlflow

        # Get configuration from environment or parameters
        tracking_uri = tracking_uri or os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000")
        experiment_name = experiment_name or os.getenv("MLFLOW_EXPERIMENT_NAME", "intellibooks-agents")
        artifact_root = artifact_root or os.getenv("MLFLOW_ARTIFACT_ROOT", "./mlflow_artifacts")

        # Set tracking URI
        mlflow.set_tracking_uri(tracking_uri)

        # Create or get experiment
        try:
            experiment_id = mlflow.create_experiment(experiment_name)
            logger.info(f"Created MLflow experiment: {experiment_name} (id: {experiment_id})")
        except Exception:
            # Experiment already exists, get it
            experiment = mlflow.get_experiment_by_name(experiment_name)
            if experiment:
                experiment_id = experiment.experiment_id
                logger.info(f"Using existing MLflow experiment: {experiment_name} (id: {experiment_id})")
            else:
                # Fallback: use default experiment
                logger.warning(f"Could not create or find experiment {experiment_name}, using default")
                experiment_id = None

        if experiment_id:
            mlflow.set_experiment(experiment_name)

        # Ensure artifact root directory exists
        if artifact_root and not artifact_root.startswith(("s3://", "gs://", "azure://")):
            artifact_path = Path(artifact_root)
            artifact_path.mkdir(parents=True, exist_ok=True)
            logger.info(f"MLflow artifact root: {artifact_path.absolute()}")

        _mlflow_enabled = True
        logger.info(f"MLflow initialized: tracking_uri={tracking_uri}, experiment={experiment_name}")
        return True

    except ImportError as e:
        logger.warning(f"MLflow packages not installed: {e}")
        _mlflow_enabled = False
        return False
    except Exception as e:
        logger.error(f"Failed to initialize MLflow: {e}")
        _mlflow_enabled = False
        return False


def is_mlflow_enabled() -> bool:
    """Check if MLflow is enabled and initialized."""
    return _mlflow_enabled


def get_mlflow_client():
    """Get MLflow client if available."""
    if not _mlflow_enabled:
        return None

    try:
        import mlflow
        return mlflow
    except ImportError:
        return None


def get_experiment_name() -> str:
    """Get current MLflow experiment name."""
    return os.getenv("MLFLOW_EXPERIMENT_NAME", "intellibooks-agents")
