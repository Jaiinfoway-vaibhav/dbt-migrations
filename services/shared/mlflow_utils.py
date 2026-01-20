"""Utility functions for MLflow experiment logging."""

import logging
import json
import time
from typing import Dict, Any, Optional, List
from contextlib import contextmanager
from services.shared.text_cleaner import clean_dict_for_mlflow

logger = logging.getLogger(__name__)



def sanitize_text_for_mlflow(text: str) -> str:
    """
    Sanitize text to remove or replace emojis and ensure UTF-8 compatibility.
    
    This is needed because MLflow's log_text() on Windows may use 'charmap' encoding
    which can't handle Unicode emojis.
    
    Uses the standalone text_cleaner utility for consistency.
    
    Args:
        text: Input text that may contain emojis
        
    Returns:
        Sanitized text with emojis removed
    """
    from services.shared.text_cleaner import sanitize_for_encoding
    return sanitize_for_encoding(text, encoding='utf-8')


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
        # logger.info("[CharmapTest] Logging text -> : %s", text)
        # Try to log as-is first (MLflow should handle UTF-8)
        mlflow_module.log_text(text, artifact_path)
        return True
    except (UnicodeEncodeError, UnicodeDecodeError) as e:
        # If encoding fails, sanitize and try again
        logger.warning(
            ("Encoding error logging %s, sanitizing text: %s"),
            artifact_path,
            sanitize_text_for_mlflow(str(e)),
        )
        try:
            sanitized = sanitize_text_for_mlflow(text)
            logger.info("Sanitized text for %s, retrying log_text", artifact_path)
            mlflow_module.log_text(str(sanitized), str(artifact_path))
            return True
        except Exception as e2:
            logger.error(
                "Failed to log %s even after sanitization: %s",
                artifact_path,
                sanitize_text_for_mlflow(str(e2)),
            )
            return False
    except Exception as e:
        logger.error(
            "Unexpected error logging %s: %s",
            artifact_path,
            sanitize_text_for_mlflow(str(e)),
        )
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
        from services.shared.mlflow_config import get_mlflow_client, is_mlflow_enabled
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
        # Clean all parameter values to remove emojis
        cleaned_params = {}
        for key, value in params.items():
            cleaned_key = sanitize_text_for_mlflow(str(key))
            # Convert value to string and clean it, but preserve numeric/boolean types
            if isinstance(value, (int, float, bool)):
                cleaned_params[cleaned_key] = value
            else:
                cleaned_params[cleaned_key] = sanitize_text_for_mlflow(str(value))
        logger.info(f"📊 [MLflow] Prepared parameters: {cleaned_params}")

        # Prepare tags
        tags = {
            "agent_type": "dynamic_agent",
            "created_by": user_id,
        }
        if phoenix_trace_id:
            tags["phoenix_trace_id"] = phoenix_trace_id
        logger.info(f"📊 [MLflow] Prepared tags: {tags}")

        # Start MLflow run - clean run name
        run_name = f"agent_{agent_id}"
        cleaned_run_name = sanitize_text_for_mlflow(run_name)
        logger.info(f"📊 [MLflow] Starting MLflow run: {cleaned_run_name}")
        with mlflow.start_run(run_name=cleaned_run_name, nested=False) as run:
            # Add description content for quick inspection in UI
            tool_names = []
            for tool in tools_config:
                if isinstance(tool, dict):
                    name = tool.get("name")
                    if name:
                        tool_names.append(name)
                else:
                    try:
                        name = getattr(tool, "name", None)
                        if name:
                            tool_names.append(name)
                    except Exception:
                        pass

            # Extract tool description diagnostics if available
            tool_description_diagnostics = agent_config.get("_tool_description_diagnostics", {})
            tool_descriptions_before = tool_description_diagnostics.get("before_agent_creation", [])
            tool_descriptions_after = tool_description_diagnostics.get("after_agent_creation", [])
            
            # Build tool description summary for description payload
            tool_description_summary = []
            for tool_info in tool_descriptions_before:
                tool_description_summary.append({
                    "name": tool_info.get("name", "unknown"),
                    "type": tool_info.get("type", "unknown"),
                    "has_description": bool(tool_info.get("description")),
                    "description_preview": (tool_info.get("description") or tool_info.get("__doc__") or "")[:100] if tool_info.get("description") or tool_info.get("__doc__") else None,
                })
            
            description_payload = {
                "type": "agent_config",
                "agent_id": agent_id,
                "user_id": user_id,
                "run_id": run.info.run_id,
                "artifact_uri": mlflow.get_artifact_uri(),
                "system_prompt": agent_config.get("system_prompt", ""),
                "tools_count": len(tools_config),
                "tool_names": tool_names,
                "tool_description_summary": tool_description_summary,
                "subagents_count": len(sub_agents_config),
                "hil_enabled": hil_config.get("enable_hil", False) if hil_config else False,
            }
            description_json = json.dumps(description_payload, indent=2, default=str, ensure_ascii=True)
            # MLflow tag values have a 5000 character limit - trim if necessary
            max_tag_length = 5000
            if len(description_json) > max_tag_length:
                truncated_json = description_json[:max_tag_length]
                # Add truncation indicator if we had to trim
                original_length = len(description_json)
                truncation_msg = f"\n... [TRUNCATED: original length was {original_length} chars, trimmed to {max_tag_length}]"
                # Ensure we don't exceed limit with truncation message
                available_space = max_tag_length - len(truncated_json)
                if available_space > len(truncation_msg):
                    truncated_json = truncated_json[:max_tag_length - len(truncation_msg)] + truncation_msg
                else:
                    # If no space, just truncate more aggressively
                    truncated_json = description_json[:max_tag_length - 50] + "\n... [TRUNCATED]"
                mlflow.set_tag("mlflow.note.content", truncated_json)
            else:
                mlflow.set_tag("mlflow.note.content", description_json)

            # Log parameters
            logger.info(f"📊 [MLflow] Sending parameters to MLflow...")
            mlflow.log_params(cleaned_params)
            logger.info(f"📊 [MLflow] ✅ Parameters sent successfully")

            # Log tags
            logger.info(f"📊 [MLflow] Sending tags to MLflow...")
            for key, value in tags.items():
                # Clean tag values to remove emojis
                cleaned_key = sanitize_text_for_mlflow(str(key))
                cleaned_value = sanitize_text_for_mlflow(str(value))
                mlflow.set_tag(cleaned_key, cleaned_value)
            logger.info(f"📊 [MLflow] ✅ Tags sent successfully")

            # Store full agent config as artifact
            logger.info(f"📊 [MLflow] Uploading agent_config.json artifact...")
            # Clean agent config before converting to JSON
            cleaned_config = clean_dict_for_mlflow(agent_config)
            config_json = json.dumps(cleaned_config, indent=2, default=str)
            if not safe_log_text(mlflow, config_json, "agent_config.json"):
                logger.warning(f"📊 [MLflow] ⚠️ Failed to upload agent_config.json")
            else:
                logger.info(f"📊 [MLflow] ✅ agent_config.json uploaded")

            # Store system prompt if available
            system_prompt = agent_config.get("system_prompt", "")
            if system_prompt:
                logger.info(f"📊 [MLflow] Uploading system_prompt.txt artifact...")
                cleaned_prompt = sanitize_text_for_mlflow(str(system_prompt))
                if not safe_log_text(mlflow, cleaned_prompt, "system_prompt.txt"):
                    logger.warning(f"📊 [MLflow] ⚠️ Failed to upload system_prompt.txt")
                else:
                    logger.info(f"📊 [MLflow] ✅ system_prompt.txt uploaded")

            # Store tools list
            if tools_config:
                logger.info(f"📊 [MLflow] Uploading tools_config.json artifact...")
                # Clean tools config before converting to JSON
                cleaned_tools = clean_dict_for_mlflow(tools_config)
                tools_json = json.dumps(cleaned_tools, indent=2, default=str)
                if not safe_log_text(mlflow, tools_json, "tools_config.json"):
                    logger.warning(f"📊 [MLflow] ⚠️ Failed to upload tools_config.json")
                else:
                    logger.info(f"📊 [MLflow] ✅ tools_config.json uploaded")
            
            # Store tool description diagnostics if available
            if tool_description_diagnostics:
                logger.info(f"📊 [MLflow] Uploading tool_description_diagnostics.json artifact...")
                # Clean diagnostics before converting to JSON
                cleaned_diagnostics = clean_dict_for_mlflow(tool_description_diagnostics)
                diagnostics_json = json.dumps(cleaned_diagnostics, indent=2, default=str)
                if not safe_log_text(mlflow, diagnostics_json, "tool_description_diagnostics.json"):
                    logger.warning(f"📊 [MLflow] ⚠️ Failed to upload tool_description_diagnostics.json")
                else:
                    logger.info(f"📊 [MLflow] ✅ tool_description_diagnostics.json uploaded")

            # Store sub-agents configuration
            if sub_agents_config:
                logger.info(f"📊 [MLflow] Uploading sub_agents_config.json artifact...")
                # Clean sub-agents config before converting to JSON
                cleaned_sub_agents = clean_dict_for_mlflow(sub_agents_config)
                sub_agents_json = json.dumps(cleaned_sub_agents, indent=2, default=str)
                if not safe_log_text(mlflow, sub_agents_json, "sub_agents_config.json"):
                    logger.warning(f"📊 [MLflow] ⚠️ Failed to upload sub_agents_config.json")
                else:
                    logger.info(f"📊 [MLflow] ✅ sub_agents_config.json uploaded")

            # Store memory configuration
            if memory_config:
                logger.info(f"📊 [MLflow] Uploading memory_config.json artifact...")
                # Clean memory config before converting to JSON
                cleaned_memory = clean_dict_for_mlflow(memory_config)
                memory_json = json.dumps(cleaned_memory, indent=2, default=str)
                if not safe_log_text(mlflow, memory_json, "memory_config.json"):
                    logger.warning(f"📊 [MLflow] ⚠️ Failed to upload memory_config.json")
                else:
                    logger.info(f"📊 [MLflow] ✅ memory_config.json uploaded")

            # Store HIL configuration
            if hil_config:
                logger.info(f"📊 [MLflow] Uploading hil_config.json artifact...")
                # Clean HIL config before converting to JSON
                cleaned_hil = clean_dict_for_mlflow(hil_config)
                hil_json = json.dumps(cleaned_hil, indent=2, default=str)
                if not safe_log_text(mlflow, hil_json, "hil_config.json"):
                    logger.warning(f"📊 [MLflow] ⚠️ Failed to upload hil_config.json")
                else:
                    logger.info(f"📊 [MLflow] ✅ hil_config.json uploaded")

            # Store metadata if available
            if metadata:
                logger.info(f"📊 [MLflow] Uploading metadata.json artifact...")
                # Clean metadata before converting to JSON
                cleaned_metadata = clean_dict_for_mlflow(metadata)
                metadata_json = json.dumps(cleaned_metadata, indent=2, default=str)
                if not safe_log_text(mlflow, metadata_json, "metadata.json"):
                    logger.warning(f"📊 [MLflow] ⚠️ Failed to upload metadata.json")
                else:
                    logger.info(f"📊 [MLflow] ✅ metadata.json uploaded")

            run_id = run.info.run_id
            logger.info(f"📊 ✅ Successfully logged agent config to MLflow: run_id={run_id}, agent_id={agent_id}")
            return run_id

    except Exception as e:
        logger.warning(f"Failed to log agent config to MLflow: {e}", json.dumps(agent_config, indent=2, default=str))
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
        from services.shared.mlflow_config import get_mlflow_client, is_mlflow_enabled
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

        # Prepare description content for execution runs
        tool_call_names = []
        if tool_calls:
            for call in tool_calls:
                if isinstance(call, dict):
                    name = call.get("name")
                    if name:
                        tool_call_names.append(name)
                else:
                    try:
                        name = getattr(call, "name", None)
                        if name:
                            tool_call_names.append(name)
                    except Exception:
                        pass

        # Helper function to trim error strings to 5000 chars
        def trim_error_for_description(error_data: Any, max_length: int = 5000) -> Any:
            """Recursively trim error strings in error_info dict to max_length chars."""
            if isinstance(error_data, str):
                if len(error_data) > max_length:
                    return error_data[:max_length - 50] + f"\n... [TRUNCATED: original length was {len(error_data)} chars, trimmed to {max_length}]"
                return error_data
            elif isinstance(error_data, dict):
                return {k: trim_error_for_description(v, max_length) for k, v in error_data.items()}
            elif isinstance(error_data, list):
                return [trim_error_for_description(item, max_length) for item in error_data]
            return error_data
        
        # Trim error_info if present before adding to description
        trimmed_error_info = None
        if error_info:
            trimmed_error_info = trim_error_for_description(error_info, max_length=5000)
        
        description_payload = {
            "type": "agent_execution",
            "agent_id": agent_id,
            "session_id": session_id,
            "user_input": str(user_input) if user_input else None,
            "error_info": trimmed_error_info,
            "tool_calls_count": len(tool_calls) if tool_calls else 0,
            "tool_names": tool_call_names,
        }
        
        # Helper function to safely set MLflow note tag with 5000 char limit
        def safe_set_note_tag(tag_value: str):
            """Set mlflow.note.content tag, trimming to 5000 chars if needed."""
            max_tag_length = 5000
            if len(tag_value) > max_tag_length:
                truncated = tag_value[:max_tag_length]
                original_length = len(tag_value)
                truncation_msg = f"\n... [TRUNCATED: original length was {original_length} chars, trimmed to {max_tag_length}]"
                available_space = max_tag_length - len(truncated)
                if available_space > len(truncation_msg):
                    truncated = truncated[:max_tag_length - len(truncation_msg)] + truncation_msg
                else:
                    truncated = tag_value[:max_tag_length - 50] + "\n... [TRUNCATED]"
                mlflow.set_tag("mlflow.note.content", truncated)
            else:
                mlflow.set_tag("mlflow.note.content", tag_value)

        # Helper function to log artifacts
        def log_execution_artifacts(run_context):
            artifacts_logged = []
            
            # Log user input
            if user_input:
                # Clean user input before logging
                cleaned_input = sanitize_text_for_mlflow(str(user_input))
                logger.info(f"📊 [MLflow] Uploading user_input.txt artifact...")
                if safe_log_text(mlflow, cleaned_input, "user_input.txt"):
                    artifacts_logged.append("user_input.txt")
                    logger.info(f"📊 [MLflow] ✅ user_input.txt uploaded")
                else:
                    logger.warning(f"📊 [MLflow] ⚠️ Failed to upload user_input.txt")
            
            # Log agent response
            if agent_response:
                try:
                    # Clean the response data before converting to JSON
                    from services.shared.text_cleaner import clean_dict_for_mlflow
                    cleaned_response = clean_dict_for_mlflow(agent_response)
                    
                    if isinstance(cleaned_response, dict):
                        response_json = json.dumps(cleaned_response, indent=2, default=str)
                    elif isinstance(cleaned_response, list):
                        response_json = json.dumps(cleaned_response, indent=2, default=str)
                    else:
                        response_json = sanitize_text_for_mlflow(str(cleaned_response))
                    
                    logger.info(f"📊 [MLflow] Uploading agent_response.json artifact...")
                    if safe_log_text(mlflow, response_json, "agent_response.json"):
                        artifacts_logged.append("agent_response.json")
                        logger.info(f"📊 [MLflow] ✅ agent_response.json uploaded")
                    else:
                        logger.warning(f"📊 [MLflow] ⚠️ Failed to upload agent_response.json")
                    
                    # Also log the complete result structure as a separate artifact for detailed analysis
                    # This includes the full messages array, todos, files, and any other top-level keys
                    if isinstance(cleaned_response, dict):
                        complete_result_json = json.dumps(cleaned_response, indent=2, default=str, ensure_ascii=False)
                        logger.info(f"📊 [MLflow] Uploading complete_agent_result.json artifact (full structure)...")
                        if safe_log_text(mlflow, complete_result_json, "complete_agent_result.json"):
                            artifacts_logged.append("complete_agent_result.json")
                            logger.info(f"📊 [MLflow] ✅ complete_agent_result.json uploaded")
                        else:
                            logger.warning(f"📊 [MLflow] ⚠️ Failed to upload complete_agent_result.json")
                except Exception as e:
                    logger.warning(f"📊 [MLflow] Failed to log agent response: {e}")
            
            # Log tool calls
            if tool_calls:
                try:
                    # Clean tool calls before converting to JSON
                    from services.shared.text_cleaner import clean_dict_for_mlflow
                    cleaned_tool_calls = clean_dict_for_mlflow(tool_calls)
                    tool_calls_json = json.dumps(cleaned_tool_calls, indent=2, default=str)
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
                    # Clean error info before converting to JSON
                    from services.shared.text_cleaner import clean_dict_for_mlflow
                    cleaned_error_info = clean_dict_for_mlflow(error_info)
                    error_json = json.dumps(cleaned_error_info, indent=2, default=str)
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
            cleaned_run_name = sanitize_text_for_mlflow(run_name)
            logger.info(f"📊 [MLflow] Starting nested MLflow run: {cleaned_run_name} (parent: {parent_run_id})")
            with mlflow.start_run(run_name=cleaned_run_name, nested=True) as run:
                description_payload["run_id"] = run.info.run_id
                description_payload["artifact_uri"] = mlflow.get_artifact_uri()
                description_json_updated = json.dumps(description_payload, indent=2, default=str, ensure_ascii=True)
                safe_set_note_tag(description_json_updated)
                logger.info(f"📊 [MLflow] Sending metrics to MLflow: {metrics}")
                # Clean metric values (convert to strings and sanitize if needed)
                cleaned_metrics = {}
                for key, value in metrics.items():
                    cleaned_key = sanitize_text_for_mlflow(str(key))
                    if isinstance(value, (int, float, bool)):
                        cleaned_metrics[cleaned_key] = value
                    else:
                        cleaned_metrics[cleaned_key] = sanitize_text_for_mlflow(str(value))
                mlflow.log_metrics(cleaned_metrics)
                logger.info(f"📊 [MLflow] ✅ Metrics sent successfully")
                
                logger.info(f"📊 [MLflow] Sending tags to MLflow...")
                for key, value in tags.items():
                    # Clean tag values to remove emojis
                    cleaned_key = sanitize_text_for_mlflow(str(key))
                    cleaned_value = sanitize_text_for_mlflow(str(value))
                    mlflow.set_tag(cleaned_key, cleaned_value)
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
                description_payload["run_id"] = run_id
                description_payload["artifact_uri"] = mlflow.get_artifact_uri()
                description_json_updated = json.dumps(description_payload, indent=2, default=str, ensure_ascii=True)
                safe_set_note_tag(description_json_updated)
                logger.info(f"📊 [MLflow] Sending metrics to MLflow: {metrics}")
                # Clean metric values (convert to strings and sanitize if needed)
                cleaned_metrics = {}
                for key, value in metrics.items():
                    cleaned_key = sanitize_text_for_mlflow(str(key))
                    if isinstance(value, (int, float, bool)):
                        cleaned_metrics[cleaned_key] = value
                    else:
                        cleaned_metrics[cleaned_key] = sanitize_text_for_mlflow(str(value))
                mlflow.log_metrics(cleaned_metrics)
                logger.info(f"📊 [MLflow] ✅ Metrics sent successfully")
                
                # Log artifacts
                log_execution_artifacts(None)
                
                logger.info(f"📊 ✅ Successfully logged execution metrics to existing run: run_id={run_id}, metrics={metrics}")
            return run_id
        else:
            # Standalone run
            run_name = f"execution_{agent_id}_{int(time.time())}"
            cleaned_run_name = sanitize_text_for_mlflow(run_name)
            logger.info(f"📊 [MLflow] Starting standalone MLflow run: {cleaned_run_name}")
            with mlflow.start_run(run_name=cleaned_run_name) as run:
                description_payload["run_id"] = run.info.run_id
                description_payload["artifact_uri"] = mlflow.get_artifact_uri()
                description_json_updated = json.dumps(description_payload, indent=2, default=str, ensure_ascii=True)
                safe_set_note_tag(description_json_updated)
                logger.info(f"📊 [MLflow] Sending metrics to MLflow: {metrics}")
                # Clean metric values (convert to strings and sanitize if needed)
                cleaned_metrics = {}
                for key, value in metrics.items():
                    cleaned_key = sanitize_text_for_mlflow(str(key))
                    if isinstance(value, (int, float, bool)):
                        cleaned_metrics[cleaned_key] = value
                    else:
                        cleaned_metrics[cleaned_key] = sanitize_text_for_mlflow(str(value))
                mlflow.log_metrics(cleaned_metrics)
                logger.info(f"📊 [MLflow] ✅ Metrics sent successfully")
                
                logger.info(f"📊 [MLflow] Sending tags to MLflow...")
                for key, value in tags.items():
                    # Clean tag values to remove emojis
                    cleaned_key = sanitize_text_for_mlflow(str(key))
                    cleaned_value = sanitize_text_for_mlflow(str(value))
                    mlflow.set_tag(cleaned_key, cleaned_value)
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
        from services.shared.mlflow_config import get_mlflow_client, is_mlflow_enabled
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
        cleaned_run_name = sanitize_text_for_mlflow(run_name)
        logger.info(f"📊 [MLflow] Starting MLflow run: {cleaned_run_name}")
        with mlflow.start_run(run_name=cleaned_run_name) as run:
            # Log configuration parameters - clean config values first
            cleaned_config = {}
            for key, value in config.items():
                cleaned_key = sanitize_text_for_mlflow(str(key))
                if isinstance(value, (int, float, bool)):
                    cleaned_config[cleaned_key] = value
                else:
                    cleaned_config[cleaned_key] = sanitize_text_for_mlflow(str(value))
            logger.info(f"📊 [MLflow] Sending config parameters to MLflow: {cleaned_config}")
            mlflow.log_params(cleaned_config)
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
                # Clean tag values to remove emojis
                cleaned_key = sanitize_text_for_mlflow(str(key))
                cleaned_value = sanitize_text_for_mlflow(str(value))
                mlflow.set_tag(cleaned_key, cleaned_value)
            logger.info(f"📊 [MLflow] ✅ Tags sent successfully")

            # Store full evaluation result as artifact
            logger.info(f"📊 [MLflow] Uploading evaluation_result.json artifact...")
            # Clean evaluation result before converting to JSON
            from services.shared.text_cleaner import clean_dict_for_mlflow
            cleaned_eval_result = clean_dict_for_mlflow(evaluation_result)
            result_json = json.dumps(cleaned_eval_result, indent=2, default=str)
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
        from services.shared.mlflow_config import get_mlflow_client, is_mlflow_enabled
        import mlflow

        if not is_mlflow_enabled():
            yield None
            return

        mlflow_client = get_mlflow_client()
        if not mlflow_client:
            yield None
            return

        cleaned_run_name = sanitize_text_for_mlflow(run_name)
        with mlflow.start_run(run_name=cleaned_run_name) as run:
            if params:
                # Clean params values
                cleaned_params = {}
                for key, value in params.items():
                    cleaned_key = sanitize_text_for_mlflow(str(key))
                    if isinstance(value, (int, float, bool)):
                        cleaned_params[cleaned_key] = value
                    else:
                        cleaned_params[cleaned_key] = sanitize_text_for_mlflow(str(value))
                mlflow.log_params(cleaned_params)
            if tags:
                for key, value in tags.items():
                    # Clean tag values to remove emojis
                    cleaned_key = sanitize_text_for_mlflow(str(key))
                    cleaned_value = sanitize_text_for_mlflow(str(value))
                    mlflow.set_tag(cleaned_key, cleaned_value)
            yield run

    except Exception as e:
        logger.warning(f"Failed to create MLflow run context: {e}")
        yield None
