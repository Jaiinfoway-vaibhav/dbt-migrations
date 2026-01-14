"""Utility functions for MLflow experiment logging."""

import logging
import json
import time
import re
import sys
from typing import Dict, Any, Optional, List
from contextlib import contextmanager
from pathlib import Path

logger = logging.getLogger(__name__)


def sanitize_text_for_mlflow(text: str) -> str:
    """
    Sanitize text to remove or replace emojis and ensure UTF-8 compatibility.
    
    This is needed because MLflow's log_text() on Windows may use 'charmap' encoding
    which can't handle Unicode emojis.
    
    Args:
        text: Input text that may contain emojis
        
    Returns:
        Sanitized text with emojis removed
    """
    if not isinstance(text, str):
        return text
    
    # Remove emojis and other non-ASCII characters that might cause encoding issues
    # Keep ASCII and common Unicode characters (letters, numbers, punctuation)
    # This regex removes emojis but keeps most Unicode text
    emoji_pattern = re.compile(
        "["
        "\U0001F600-\U0001F64F"  # emoticons
        "\U0001F300-\U0001F5FF"  # symbols & pictographs
        "\U0001F680-\U0001F6FF"  # transport & map symbols
        "\U0001F1E0-\U0001F1FF"  # flags (iOS)
        "\U00002702-\U000027B0"  # dingbats
        "\U000024C2-\U0001F251"  # enclosed characters
        "]+",
        flags=re.UNICODE
    )
    
    # Remove emojis
    sanitized = emoji_pattern.sub('', text)
    
    # Ensure the text can be encoded as UTF-8
    try:
        sanitized.encode('utf-8')
    except UnicodeEncodeError:
        # If still can't encode, remove all non-ASCII characters
        sanitized = sanitized.encode('ascii', errors='ignore').decode('ascii')
    
    return sanitized


def safe_log_text(mlflow_module, text: str, artifact_path: str) -> bool:
    """
    Safely log text to MLflow with proper encoding handling.
    
    Args:
        mlflow_module: The mlflow module
        text: Text to log
        artifact_path: Path for the artifact
        
    Returns:
        True if successful, False otherwise
    """
    try:
        # Try to log as-is first (MLflow should handle UTF-8)
        mlflow_module.log_text(text, artifact_path)
        return True
    except (UnicodeEncodeError, UnicodeDecodeError) as e:
        # If encoding fails, sanitize and try again
        logger.warning(f"Encoding error logging {artifact_path}, sanitizing text: {e}")
        try:
            sanitized = sanitize_text_for_mlflow(text)
            mlflow_module.log_text(sanitized, artifact_path)
            return True
        except Exception as e2:
            logger.error(f"Failed to log {artifact_path} even after sanitization: {e2}")
            return False
    except Exception as e:
        logger.error(f"Unexpected error logging {artifact_path}: {e}")
        return False


def log_agent_config(
    agent_config: Dict[str, Any],
    agent_id: str,
    user_id: str,
    phoenix_trace_id: Optional[str] = None,
) -> Optional[str]:
    """
    Log agent configuration to MLflow.

    Args:
        agent_config: Agent configuration dictionary
        agent_id: Agent ID
        user_id: User ID
        phoenix_trace_id: Optional Phoenix trace ID for linking

    Returns:
        MLflow run ID if successful, None otherwise
    """
    try:
        from shared.mlflow_config import get_mlflow_client, is_mlflow_enabled
        import mlflow

        if not is_mlflow_enabled():
            return None

        mlflow_client = get_mlflow_client()
        if not mlflow_client:
            return None

        # Extract parameters from agent config
        llm_config = agent_config.get("llm_config", {})
        tools_config = agent_config.get("tools", [])
        sub_agents_config = agent_config.get("sub_agents", [])
        memory_config = agent_config.get("memory", {})
        hil_config = agent_config.get("hil_config", {})
        metadata = agent_config.get("metadata", {})

        # Prepare parameters
        params = {
            "agent_id": agent_id,
            "user_id": user_id,
            "llm_provider": llm_config.get("provider", "unknown"),
            "llm_model": llm_config.get("model", "unknown"),
            "temperature": llm_config.get("temperature", 0.7),
            "tools_count": len(tools_config),
            "subagents_count": len(sub_agents_config),
            "memory_enabled": memory_config.get("enable_memory", False),
            "hil_enabled": hil_config.get("enable_hil", False) if hil_config else False,
        }
        logger.info(f"📊 [MLflow] Prepared parameters: {params}")

        # Prepare tags
        tags = {
            "agent_type": "dynamic_agent",
            "created_by": user_id,
        }
        if phoenix_trace_id:
            tags["phoenix_trace_id"] = phoenix_trace_id
        logger.info(f"📊 [MLflow] Prepared tags: {tags}")

        # Start MLflow run
        run_name = f"agent_{agent_id}"
        logger.info(f"📊 [MLflow] Starting MLflow run: {run_name}")
        with mlflow.start_run(run_name=run_name, nested=False) as run:
            # Log parameters
            logger.info(f"📊 [MLflow] Sending parameters to MLflow...")
            mlflow.log_params(params)
            logger.info(f"📊 [MLflow] ✅ Parameters sent successfully")

            # Log tags
            logger.info(f"📊 [MLflow] Sending tags to MLflow...")
            for key, value in tags.items():
                mlflow.set_tag(key, value)
            logger.info(f"📊 [MLflow] ✅ Tags sent successfully")

            # Store full agent config as artifact
            logger.info(f"📊 [MLflow] Uploading agent_config.json artifact...")
            config_json = json.dumps(agent_config, indent=2, default=str)
            if not safe_log_text(mlflow, config_json, "agent_config.json"):
                logger.warning(f"📊 [MLflow] ⚠️ Failed to upload agent_config.json")
            else:
                logger.info(f"📊 [MLflow] ✅ agent_config.json uploaded")

            # Store system prompt if available
            system_prompt = agent_config.get("system_prompt", "")
            if system_prompt:
                logger.info(f"📊 [MLflow] Uploading system_prompt.txt artifact...")
                if not safe_log_text(mlflow, system_prompt, "system_prompt.txt"):
                    logger.warning(f"📊 [MLflow] ⚠️ Failed to upload system_prompt.txt")
                else:
                    logger.info(f"📊 [MLflow] ✅ system_prompt.txt uploaded")

            # Store tools list
            if tools_config:
                logger.info(f"📊 [MLflow] Uploading tools_config.json artifact...")
                tools_json = json.dumps(tools_config, indent=2, default=str)
                if not safe_log_text(mlflow, tools_json, "tools_config.json"):
                    logger.warning(f"📊 [MLflow] ⚠️ Failed to upload tools_config.json")
                else:
                    logger.info(f"📊 [MLflow] ✅ tools_config.json uploaded")

            # Store sub-agents configuration
            if sub_agents_config:
                logger.info(f"📊 [MLflow] Uploading sub_agents_config.json artifact...")
                sub_agents_json = json.dumps(sub_agents_config, indent=2, default=str)
                if not safe_log_text(mlflow, sub_agents_json, "sub_agents_config.json"):
                    logger.warning(f"📊 [MLflow] ⚠️ Failed to upload sub_agents_config.json")
                else:
                    logger.info(f"📊 [MLflow] ✅ sub_agents_config.json uploaded")

            # Store memory configuration
            if memory_config:
                logger.info(f"📊 [MLflow] Uploading memory_config.json artifact...")
                memory_json = json.dumps(memory_config, indent=2, default=str)
                if not safe_log_text(mlflow, memory_json, "memory_config.json"):
                    logger.warning(f"📊 [MLflow] ⚠️ Failed to upload memory_config.json")
                else:
                    logger.info(f"📊 [MLflow] ✅ memory_config.json uploaded")

            # Store HIL configuration
            if hil_config:
                logger.info(f"📊 [MLflow] Uploading hil_config.json artifact...")
                hil_json = json.dumps(hil_config, indent=2, default=str)
                if not safe_log_text(mlflow, hil_json, "hil_config.json"):
                    logger.warning(f"📊 [MLflow] ⚠️ Failed to upload hil_config.json")
                else:
                    logger.info(f"📊 [MLflow] ✅ hil_config.json uploaded")

            # Store metadata if available
            if metadata:
                logger.info(f"📊 [MLflow] Uploading metadata.json artifact...")
                metadata_json = json.dumps(metadata, indent=2, default=str)
                if not safe_log_text(mlflow, metadata_json, "metadata.json"):
                    logger.warning(f"📊 [MLflow] ⚠️ Failed to upload metadata.json")
                else:
                    logger.info(f"📊 [MLflow] ✅ metadata.json uploaded")

            run_id = run.info.run_id
            logger.info(f"📊 ✅ Successfully logged agent config to MLflow: run_id={run_id}, agent_id={agent_id}")
            return run_id

    except Exception as e:
        logger.warning(f"Failed to log agent config to MLflow: {e}")
        return None


def log_agent_execution_metrics(
    agent_id: str,
    metrics: Dict[str, float],
    run_id: Optional[str] = None,
    parent_run_id: Optional[str] = None,
    phoenix_trace_id: Optional[str] = None,
    user_input: Optional[str] = None,
    agent_response: Optional[Any] = None,
    tool_calls: Optional[List[Dict[str, Any]]] = None,
    error_info: Optional[Dict[str, Any]] = None,
    session_id: Optional[str] = None,
) -> Optional[str]:
    """
    Log agent execution metrics to MLflow.

    Args:
        agent_id: Agent ID
        metrics: Dictionary of metrics (latency_ms, token_count, tool_calls_count, etc.)
        run_id: Optional existing run ID to log to
        parent_run_id: Optional parent run ID (agent creation run)
        phoenix_trace_id: Optional Phoenix trace ID for linking
        user_input: Optional user input message
        agent_response: Optional agent response (messages, result dict, etc.)
        tool_calls: Optional list of tool calls made during execution
        error_info: Optional error information if execution failed
        session_id: Optional session ID for context

    Returns:
        MLflow run ID if successful, None otherwise
    """
    try:
        from shared.mlflow_config import get_mlflow_client, is_mlflow_enabled
        import mlflow

        if not is_mlflow_enabled():
            return None

        mlflow_client = get_mlflow_client()
        if not mlflow_client:
            return None

        # Prepare tags
        tags = {
            "agent_id": agent_id,
            "execution_type": "agent_invocation",
        }
        if phoenix_trace_id:
            tags["phoenix_trace_id"] = phoenix_trace_id
        if session_id:
            tags["session_id"] = session_id
        
        logger.info(f"📊 [MLflow] Prepared execution metrics: {metrics}")
        logger.info(f"📊 [MLflow] Prepared tags: {tags}")

        # Helper function to log artifacts
        def log_execution_artifacts(run_context):
            artifacts_logged = []
            
            # Log user input
            if user_input:
                logger.info(f"📊 [MLflow] Uploading user_input.txt artifact...")
                if safe_log_text(mlflow, user_input, "user_input.txt"):
                    artifacts_logged.append("user_input.txt")
                    logger.info(f"📊 [MLflow] ✅ user_input.txt uploaded")
                else:
                    logger.warning(f"📊 [MLflow] ⚠️ Failed to upload user_input.txt")
            
            # Log agent response
            if agent_response:
                try:
                    if isinstance(agent_response, dict):
                        response_json = json.dumps(agent_response, indent=2, default=str)
                    elif isinstance(agent_response, list):
                        response_json = json.dumps(agent_response, indent=2, default=str)
                    else:
                        response_json = str(agent_response)
                    
                    logger.info(f"📊 [MLflow] Uploading agent_response.json artifact...")
                    if safe_log_text(mlflow, response_json, "agent_response.json"):
                        artifacts_logged.append("agent_response.json")
                        logger.info(f"📊 [MLflow] ✅ agent_response.json uploaded")
                    else:
                        logger.warning(f"📊 [MLflow] ⚠️ Failed to upload agent_response.json")
                except Exception as e:
                    logger.warning(f"📊 [MLflow] Failed to log agent response: {e}")
            
            # Log tool calls
            if tool_calls:
                try:
                    tool_calls_json = json.dumps(tool_calls, indent=2, default=str)
                    logger.info(f"📊 [MLflow] Uploading tool_calls.json artifact...")
                    if safe_log_text(mlflow, tool_calls_json, "tool_calls.json"):
                        artifacts_logged.append("tool_calls.json")
                        logger.info(f"📊 [MLflow] ✅ tool_calls.json uploaded")
                    else:
                        logger.warning(f"📊 [MLflow] ⚠️ Failed to upload tool_calls.json")
                except Exception as e:
                    logger.warning(f"📊 [MLflow] Failed to log tool calls: {e}")
            
            # Log error information if any
            if error_info:
                try:
                    error_json = json.dumps(error_info, indent=2, default=str)
                    logger.info(f"📊 [MLflow] Uploading error_info.json artifact...")
                    if safe_log_text(mlflow, error_json, "error_info.json"):
                        artifacts_logged.append("error_info.json")
                        logger.info(f"📊 [MLflow] ✅ error_info.json uploaded")
                    else:
                        logger.warning(f"📊 [MLflow] ⚠️ Failed to upload error_info.json")
                except Exception as e:
                    logger.warning(f"📊 [MLflow] Failed to log error info: {e}")
            
            if artifacts_logged:
                logger.info(f"📊 [MLflow] Uploaded {len(artifacts_logged)} artifacts: {', '.join(artifacts_logged)}")
            else:
                logger.info(f"📊 [MLflow] No artifacts to upload")
        
        # Start nested run if parent_run_id provided, otherwise standalone
        if parent_run_id:
            run_name = f"execution_{agent_id}_{int(time.time())}"
            logger.info(f"📊 [MLflow] Starting nested MLflow run: {run_name} (parent: {parent_run_id})")
            with mlflow.start_run(run_name=run_name, nested=True) as run:
                logger.info(f"📊 [MLflow] Sending metrics to MLflow: {metrics}")
                mlflow.log_metrics(metrics)
                logger.info(f"📊 [MLflow] ✅ Metrics sent successfully")
                
                logger.info(f"📊 [MLflow] Sending tags to MLflow...")
                for key, value in tags.items():
                    mlflow.set_tag(key, value)
                logger.info(f"📊 [MLflow] ✅ Tags sent successfully")
                
                # Log artifacts
                log_execution_artifacts(run)
                
                run_id = run.info.run_id
                logger.info(f"📊 ✅ Successfully logged execution metrics to MLflow: run_id={run_id}, metrics={metrics}")
                return run_id
        elif run_id:
            # Log to existing run
            logger.info(f"📊 [MLflow] Logging to existing run: {run_id}")
            with mlflow.start_run(run_id=run_id):
                logger.info(f"📊 [MLflow] Sending metrics to MLflow: {metrics}")
                mlflow.log_metrics(metrics)
                logger.info(f"📊 [MLflow] ✅ Metrics sent successfully")
                
                # Log artifacts
                log_execution_artifacts(None)
                
                logger.info(f"📊 ✅ Successfully logged execution metrics to existing run: run_id={run_id}, metrics={metrics}")
            return run_id
        else:
            # Standalone run
            run_name = f"execution_{agent_id}_{int(time.time())}"
            logger.info(f"📊 [MLflow] Starting standalone MLflow run: {run_name}")
            with mlflow.start_run(run_name=run_name) as run:
                logger.info(f"📊 [MLflow] Sending metrics to MLflow: {metrics}")
                mlflow.log_metrics(metrics)
                logger.info(f"📊 [MLflow] ✅ Metrics sent successfully")
                
                logger.info(f"📊 [MLflow] Sending tags to MLflow...")
                for key, value in tags.items():
                    mlflow.set_tag(key, value)
                logger.info(f"📊 [MLflow] ✅ Tags sent successfully")
                
                # Log artifacts
                log_execution_artifacts(run)
                
                run_id = run.info.run_id
                logger.info(f"📊 ✅ Successfully logged execution metrics to MLflow: run_id={run_id}, metrics={metrics}")
                return run_id

    except Exception as e:
        logger.warning(f"Failed to log execution metrics to MLflow: {e}")
        return None


def log_rag_evaluation(
    evaluation_result: Dict[str, Any],
    config: Dict[str, Any],
    dataset_name: Optional[str] = None,
) -> Optional[str]:
    """
    Log RAG evaluation results to MLflow.

    Args:
        evaluation_result: Evaluation results dictionary with metrics
        config: RAG configuration (embedding_model, chunk_size, top_k, etc.)
        dataset_name: Optional dataset name

    Returns:
        MLflow run ID if successful, None otherwise
    """
    try:
        from shared.mlflow_config import get_mlflow_client, is_mlflow_enabled
        import mlflow

        if not is_mlflow_enabled():
            return None

        mlflow_client = get_mlflow_client()
        if not mlflow_client:
            return None

        # Prepare metrics
        metrics = {}
        if "precision" in evaluation_result:
            metrics["precision@5"] = evaluation_result.get("precision", 0.0)
        if "recall" in evaluation_result:
            metrics["recall@10"] = evaluation_result.get("recall", 0.0)
        if "mrr" in evaluation_result:
            metrics["mrr"] = evaluation_result.get("mrr", 0.0)
        if "answer_quality_score" in evaluation_result:
            metrics["answer_quality"] = evaluation_result.get("answer_quality_score", 0.0)
        if "latency_ms" in evaluation_result:
            metrics["latency_ms"] = evaluation_result.get("latency_ms", 0.0)

        # Prepare tags
        tags = {
            "evaluation_type": "rag",
        }
        if dataset_name:
            tags["dataset"] = dataset_name

        logger.info(f"📊 [MLflow] Prepared RAG evaluation metrics: {metrics}")
        logger.info(f"📊 [MLflow] Prepared tags: {tags}")

        run_name = f"rag_eval_{dataset_name or 'default'}_{int(time.time())}"
        logger.info(f"📊 [MLflow] Starting MLflow run: {run_name}")
        with mlflow.start_run(run_name=run_name) as run:
            # Log configuration parameters
            logger.info(f"📊 [MLflow] Sending config parameters to MLflow: {config}")
            mlflow.log_params(config)
            logger.info(f"📊 [MLflow] ✅ Parameters sent successfully")

            # Log metrics
            if metrics:
                logger.info(f"📊 [MLflow] Sending metrics to MLflow: {metrics}")
                mlflow.log_metrics(metrics)
                logger.info(f"📊 [MLflow] ✅ Metrics sent successfully")
            else:
                logger.warning(f"📊 [MLflow] ⚠️ No metrics to send")

            # Log tags
            logger.info(f"📊 [MLflow] Sending tags to MLflow...")
            for key, value in tags.items():
                mlflow.set_tag(key, value)
            logger.info(f"📊 [MLflow] ✅ Tags sent successfully")

            # Store full evaluation result as artifact
            logger.info(f"📊 [MLflow] Uploading evaluation_result.json artifact...")
            result_json = json.dumps(evaluation_result, indent=2, default=str)
            if not safe_log_text(mlflow, result_json, "evaluation_result.json"):
                logger.warning(f"📊 [MLflow] ⚠️ Failed to upload evaluation_result.json")
            else:
                logger.info(f"📊 [MLflow] ✅ evaluation_result.json uploaded")

            run_id = run.info.run_id
            logger.info(f"📊 ✅ Successfully logged RAG evaluation to MLflow: run_id={run_id}, metrics={metrics}")
            return run_id

    except Exception as e:
        logger.warning(f"Failed to log RAG evaluation to MLflow: {e}")
        return None


@contextmanager
def mlflow_run_context(
    run_name: str,
    params: Optional[Dict[str, Any]] = None,
    tags: Optional[Dict[str, str]] = None,
):
    """
    Context manager for MLflow runs with automatic cleanup.

    Usage:
        with mlflow_run_context("my_experiment", params={"param1": "value1"}):
            # do work
            mlflow.log_metric("metric1", 0.95)
    """
    try:
        from shared.mlflow_config import get_mlflow_client, is_mlflow_enabled
        import mlflow

        if not is_mlflow_enabled():
            yield None
            return

        mlflow_client = get_mlflow_client()
        if not mlflow_client:
            yield None
            return

        with mlflow.start_run(run_name=run_name) as run:
            if params:
                mlflow.log_params(params)
            if tags:
                for key, value in tags.items():
                    mlflow.set_tag(key, value)
            yield run

    except Exception as e:
        logger.warning(f"Failed to create MLflow run context: {e}")
        yield None
