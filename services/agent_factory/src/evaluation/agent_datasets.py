"""Dataset management for agent evaluation."""

import json
import logging
from typing import List, Dict, Any, Optional
from pathlib import Path

from services.shared.mlflow_datasets import (
    format_dataset_for_mlflow,
    save_dataset_to_json,
    load_dataset_from_json,
)

logger = logging.getLogger(__name__)


def create_agent_dataset(
    name: str,
    queries: List[str],
    expected_responses: Optional[List[str]] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Create an agent evaluation dataset in MLflow GenAI format.

    Args:
        name: Dataset name
        queries: List of query strings (user inputs)
        expected_responses: Optional list of expected response strings
        metadata: Optional metadata dictionary

    Returns:
        Dataset in MLflow GenAI format
    """
    dataset = format_dataset_for_mlflow(
        queries=queries,
        expected_answers=expected_responses,
    )

    # Add metadata if provided
    if metadata:
        for item in dataset:
            if "metadata" not in item:
                item["metadata"] = {}
            item["metadata"].update(metadata)

    return dataset


def load_agent_dataset(file_path: str) -> Optional[List[Dict[str, Any]]]:
    """
    Load agent evaluation dataset from JSON file.

    Args:
        file_path: Path to JSON file

    Returns:
        Dataset in MLflow GenAI format if successful, None otherwise
    """
    return load_dataset_from_json(file_path)


def save_agent_dataset(
    dataset: List[Dict[str, Any]],
    file_path: str,
    name: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> bool:
    """
    Save agent evaluation dataset to JSON file.

    Args:
        dataset: Dataset in MLflow GenAI format
        file_path: Output file path
        name: Optional dataset name
        metadata: Optional metadata

    Returns:
        True if successful, False otherwise
    """
    return save_dataset_to_json(dataset, file_path, name, metadata)
