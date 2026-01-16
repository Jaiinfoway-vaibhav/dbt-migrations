"""MLflow Dataset Management Utilities for GenAI Evaluation.

Provides utilities for creating, managing, and retrieving evaluation datasets
for use with mlflow.genai.evaluate().
"""

import logging
import json
from typing import Dict, Any, Optional, List
from pathlib import Path

logger = logging.getLogger(__name__)


def create_evaluation_dataset(
    name: str,
    inputs: List[Dict[str, Any]],
    expectations: Optional[List[Dict[str, Any]]] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> Optional[str]:
    """
    Create an evaluation dataset for MLflow GenAI evaluation.

    Args:
        name: Dataset name
        inputs: List of input dictionaries (e.g., [{"question": "..."}, ...])
        expectations: Optional list of expectation dictionaries (e.g., [{"answer": "..."}, ...])
        metadata: Optional metadata dictionary

    Returns:
        Dataset ID if successful, None otherwise
    """
    try:
        from services.shared.mlflow_config import init_mlflow, is_mlflow_enabled
        import mlflow

        if not is_mlflow_enabled():
            logger.warning("MLflow not enabled, skipping dataset creation")
            return None

        init_mlflow()

        # Format data for MLflow dataset format
        dataset_data = []
        for i, input_item in enumerate(inputs):
            item = {"inputs": input_item}
            if expectations and i < len(expectations):
                item["expectations"] = expectations[i]
            dataset_data.append(item)

        # Create dataset using MLflow GenAI datasets API
        try:
            dataset = mlflow.genai.datasets.create_dataset(
                name=name,
                data=dataset_data,
                metadata=metadata or {},
            )
            logger.info(f"Created MLflow evaluation dataset: {name} (id: {dataset.dataset_id})")
            return dataset.dataset_id
        except AttributeError:
            # Fallback: MLflow GenAI datasets API might not be available
            # Store dataset data as JSON file instead
            logger.warning("MLflow GenAI datasets API not available, storing as JSON file")
            dataset_dir = Path("./mlflow_datasets")
            dataset_dir.mkdir(exist_ok=True)
            dataset_file = dataset_dir / f"{name}.json"
            
            dataset_dict = {
                "name": name,
                "data": dataset_data,
                "metadata": metadata or {},
            }
            
            with open(dataset_file, "w") as f:
                json.dump(dataset_dict, f, indent=2, default=str)
            
            logger.info(f"Stored evaluation dataset as JSON: {dataset_file}")
            return str(dataset_file)

    except Exception as e:
        logger.error(f"Failed to create evaluation dataset: {e}")
        return None


def get_evaluation_dataset(dataset_id: str) -> Optional[List[Dict[str, Any]]]:
    """
    Retrieve an evaluation dataset.

    Args:
        dataset_id: Dataset ID or file path

    Returns:
        Dataset data if successful, None otherwise
    """
    try:
        from services.shared.mlflow_config import init_mlflow, is_mlflow_enabled
        import mlflow

        if not is_mlflow_enabled():
            return None

        init_mlflow()

        # Try MLflow GenAI datasets API first
        try:
            dataset = mlflow.genai.datasets.get_dataset(dataset_id=dataset_id)
            return dataset.data
        except (AttributeError, Exception):
            # Fallback: Load from JSON file
            dataset_path = Path(dataset_id)
            if dataset_path.exists() and dataset_path.suffix == ".json":
                with open(dataset_path, "r") as f:
                    dataset_dict = json.load(f)
                return dataset_dict.get("data", [])
            
            logger.warning(f"Could not retrieve dataset: {dataset_id}")
            return None

    except Exception as e:
        logger.error(f"Failed to get evaluation dataset: {e}")
        return None


def load_dataset_from_json(file_path: str) -> Optional[List[Dict[str, Any]]]:
    """
    Load evaluation dataset from JSON file.

    Args:
        file_path: Path to JSON file

    Returns:
        Dataset data if successful, None otherwise
    """
    try:
        dataset_path = Path(file_path)
        if not dataset_path.exists():
            logger.error(f"Dataset file not found: {file_path}")
            return None

        with open(dataset_path, "r") as f:
            dataset_dict = json.load(f)

        # Handle different formats
        if isinstance(dataset_dict, list):
            return dataset_dict
        elif isinstance(dataset_dict, dict):
            return dataset_dict.get("data", dataset_dict.get("items", []))

        return None

    except Exception as e:
        logger.error(f"Failed to load dataset from JSON: {e}")
        return None


def save_dataset_to_json(
    data: List[Dict[str, Any]],
    file_path: str,
    name: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> bool:
    """
    Save evaluation dataset to JSON file.

    Args:
        data: Dataset data
        file_path: Output file path
        name: Optional dataset name
        metadata: Optional metadata

    Returns:
        True if successful, False otherwise
    """
    try:
        output_path = Path(file_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        dataset_dict = {
            "name": name or output_path.stem,
            "data": data,
            "metadata": metadata or {},
        }

        with open(output_path, "w") as f:
            json.dump(dataset_dict, f, indent=2, default=str)

        logger.info(f"Saved evaluation dataset to: {output_path}")
        return True

    except Exception as e:
        logger.error(f"Failed to save dataset to JSON: {e}")
        return False


def format_dataset_for_mlflow(
    queries: List[str],
    expected_answers: Optional[List[str]] = None,
    expected_docs: Optional[List[List[str]]] = None,
) -> List[Dict[str, Any]]:
    """
    Format data for MLflow GenAI evaluation dataset format.

    Args:
        queries: List of query strings
        expected_answers: Optional list of expected answer strings
        expected_docs: Optional list of lists of expected document IDs

    Returns:
        Formatted dataset list
    """
    dataset = []
    for i, query in enumerate(queries):
        item = {"inputs": {"question": query}}
        
        expectations = {}
        if expected_answers and i < len(expected_answers):
            expectations["expected_response"] = expected_answers[i]
        if expected_docs and i < len(expected_docs):
            expectations["expected_docs"] = expected_docs[i]
        
        if expectations:
            item["expectations"] = expectations
        
        dataset.append(item)
    
    return dataset
