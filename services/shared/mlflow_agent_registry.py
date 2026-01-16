"""MLflow Model Registry for Agent Configurations."""

import logging
import json
from typing import Dict, Any, Optional, List
from datetime import datetime

logger = logging.getLogger(__name__)


class AgentModelRegistry:
    """Registry for managing agent configurations as MLflow models."""

    def __init__(self):
        self._initialized = False

    def _ensure_initialized(self) -> bool:
        """Ensure MLflow is initialized."""
        if self._initialized:
            return True

        try:
            from services.shared.mlflow_config import init_mlflow, is_mlflow_enabled
            init_mlflow()
            self._initialized = is_mlflow_enabled()
            return self._initialized
        except Exception as e:
            logger.warning(f"Failed to initialize MLflow for registry: {e}")
            return False

    def register_agent_model(
        self,
        agent_id: str,
        agent_config: Dict[str, Any],
        model_name: str = "agent_config",
        stage: str = "None",
        description: Optional[str] = None,
    ) -> Optional[str]:
        """
        Register an agent configuration as an MLflow model.

        Args:
            agent_id: Agent ID
            agent_config: Agent configuration dictionary
            model_name: MLflow model name (default: "agent_config")
            stage: Model stage ("Staging", "Production", "Archived", or "None")
            description: Optional model description

        Returns:
            Model version if successful, None otherwise
        """
        if not self._ensure_initialized():
            return None

        try:
            import mlflow
            from services.shared.mlflow_config import get_mlflow_client

            mlflow_client = get_mlflow_client()
            if not mlflow_client:
                return None

            # Create a simple model signature (agent config as JSON)
            config_json = json.dumps(agent_config, indent=2, default=str)

            # Log model
            with mlflow.start_run(run_name=f"register_{agent_id}") as run:
                # Log the config as artifact
                mlflow.log_text(config_json, "agent_config.json")

                # Log parameters
                llm_config = agent_config.get("llm_config", {})
                mlflow.log_params({
                    "agent_id": agent_id,
                    "llm_provider": llm_config.get("provider", "unknown"),
                    "llm_model": llm_config.get("model", "unknown"),
                    "temperature": llm_config.get("temperature", 0.7),
                })

                # Register model
                model_uri = f"runs:/{run.info.run_id}/agent_config.json"
                model_version = mlflow.register_model(
                    model_uri=model_uri,
                    name=model_name,
                )

                # Transition to stage if specified
                if stage and stage != "None":
                    mlflow_client.transition_model_version_stage(
                        name=model_name,
                        version=model_version.version,
                        stage=stage,
                    )

                # Add description if provided
                if description:
                    mlflow_client.update_model_version(
                        name=model_name,
                        version=model_version.version,
                        description=description,
                    )

                logger.info(
                    f"Registered agent model: {model_name} v{model_version.version} "
                    f"(stage: {stage}, agent_id: {agent_id})"
                )
                return model_version.version

        except Exception as e:
            logger.error(f"Failed to register agent model: {e}")
            return None

    def get_agent_model(
        self,
        model_name: str,
        version: Optional[int] = None,
        stage: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieve an agent configuration from the model registry.

        Args:
            model_name: MLflow model name
            version: Optional specific version number
            stage: Optional stage ("Staging", "Production", etc.)

        Returns:
            Agent configuration dictionary if found, None otherwise
        """
        if not self._ensure_initialized():
            return None

        try:
            import mlflow
            from services.shared.mlflow_config import get_mlflow_client

            mlflow_client = get_mlflow_client()
            if not mlflow_client:
                return None

            # Get model version
            if version:
                model_version = mlflow_client.get_model_version(model_name, version)
            elif stage:
                model_version = mlflow_client.get_latest_versions(
                    model_name, stages=[stage]
                )[0]
            else:
                # Get latest version
                model_version = mlflow_client.get_latest_versions(model_name)[0]

            # Download artifact
            artifact_path = mlflow.artifacts.download_artifacts(
                run_id=model_version.run_id,
                artifact_path="agent_config.json",
            )

            # Load config
            with open(artifact_path, "r") as f:
                agent_config = json.load(f)

            logger.info(
                f"Retrieved agent model: {model_name} v{model_version.version} "
                f"(stage: {model_version.current_stage})"
            )
            return agent_config

        except Exception as e:
            logger.error(f"Failed to get agent model: {e}")
            return None

    def promote_model(
        self,
        model_name: str,
        version: int,
        stage: str,
    ) -> bool:
        """
        Promote a model version to a new stage.

        Args:
            model_name: MLflow model name
            version: Model version number
            stage: Target stage ("Staging", "Production", "Archived")

        Returns:
            True if successful, False otherwise
        """
        if not self._ensure_initialized():
            return False

        try:
            from services.shared.mlflow_config import get_mlflow_client

            mlflow_client = get_mlflow_client()
            if not mlflow_client:
                return False

            mlflow_client.transition_model_version_stage(
                name=model_name,
                version=version,
                stage=stage,
            )

            logger.info(f"Promoted model {model_name} v{version} to {stage}")
            return True

        except Exception as e:
            logger.error(f"Failed to promote model: {e}")
            return False

    def list_model_versions(
        self,
        model_name: str,
    ) -> List[Dict[str, Any]]:
        """
        List all versions of a model.

        Args:
            model_name: MLflow model name

        Returns:
            List of model version dictionaries
        """
        if not self._ensure_initialized():
            return []

        try:
            from services.shared.mlflow_config import get_mlflow_client

            mlflow_client = get_mlflow_client()
            if not mlflow_client:
                return []

            versions = mlflow_client.search_model_versions(f"name='{model_name}'")
            return [
                {
                    "version": v.version,
                    "stage": v.current_stage,
                    "run_id": v.run_id,
                    "creation_timestamp": v.creation_timestamp,
                }
                for v in versions
            ]

        except Exception as e:
            logger.error(f"Failed to list model versions: {e}")
            return []


# Global registry instance
_agent_registry = None


def get_agent_registry() -> AgentModelRegistry:
    """Get the global agent model registry instance."""
    global _agent_registry
    if _agent_registry is None:
        _agent_registry = AgentModelRegistry()
    return _agent_registry
