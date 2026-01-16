"""
Comprehensive call logging utility for MCP, RAG, and Knowledge Base calls.

This utility logs all external service calls with:
- Request data (what was called, arguments, parameters)
- Response data (what was returned)
- Timing information
- Error information (if any)
- All data is cleaned to avoid encoding issues
"""

import logging
import time
import json
from typing import Any, Dict, Optional, List
from datetime import datetime

from .text_cleaner import clean_dict_for_mlflow, sanitize_for_encoding

logger = logging.getLogger(__name__)


class CallLogger:
    """Logger for external service calls (MCP, RAG, Knowledge Base)."""
    
    @staticmethod
    def log_mcp_call(
        server_name: str,
        tool_name: str,
        arguments: Dict[str, Any],
        result: Any,
        duration_ms: float,
        session_id: Optional[str] = None,
        connection_id: Optional[str] = None,
        error: Optional[Exception] = None,
    ) -> None:
        """
        Log an MCP tool call with full details.
        
        Args:
            server_name: MCP server name
            tool_name: Tool name being called
            arguments: Tool arguments
            result: Tool result/response
            duration_ms: Call duration in milliseconds
            session_id: Optional session ID
            connection_id: Optional connection ID
            error: Optional error if call failed
        """
        try:
            # Clean all data before logging
            cleaned_args = clean_dict_for_mlflow(arguments) if isinstance(arguments, dict) else arguments
            cleaned_result = clean_dict_for_mlflow(result) if isinstance(result, (dict, list)) else result
            
            # Build log data
            log_data = {
                "type": "mcp_call",
                "server": server_name,
                "tool": tool_name,
                "arguments": cleaned_args,
                "result": cleaned_result,
                "duration_ms": duration_ms,
                "timestamp": datetime.utcnow().isoformat(),
                "success": error is None,
            }
            
            if session_id:
                log_data["session_id"] = session_id
            if connection_id:
                log_data["connection_id"] = connection_id
            if error:
                log_data["error"] = sanitize_for_encoding(str(error), encoding='utf-8')
                log_data["error_type"] = type(error).__name__
            
            # Log to regular logger
            logger.info(f"[MCP Call] {server_name}/{tool_name} - Duration: {duration_ms:.2f}ms - Success: {error is None}")
            logger.debug(f"[MCP Call] {server_name}/{tool_name} - Arguments: {json.dumps(cleaned_args, default=str, indent=2)}")
            
            # Truncate result for logging (full result might be too large)
            result_preview = str(cleaned_result)[:500] if cleaned_result else "None"
            logger.debug(f"[MCP Call] {server_name}/{tool_name} - Result preview: {result_preview}")
            
            # Try to log to MLflow if available
            try:
                from services.shared.mlflow_config import is_mlflow_enabled
                if is_mlflow_enabled():
                    import mlflow
                    # Log as a nested run or artifact
                    # We'll log it as a parameter/metric for now
                    with mlflow.start_run(nested=True, run_name=f"mcp_call_{server_name}_{tool_name}") as run:
                        mlflow.log_params({
                            "call_type": "mcp",
                            "server": sanitize_for_encoding(server_name),
                            "tool": sanitize_for_encoding(tool_name),
                            "session_id": sanitize_for_encoding(str(session_id)) if session_id else "none",
                        })
                        mlflow.log_metrics({
                            "duration_ms": duration_ms,
                            "success": 1.0 if error is None else 0.0,
                        })
                        mlflow.log_text(
                            json.dumps(log_data, indent=2, default=str),
                            "mcp_call_details.json"
                        )
            except Exception as mlflow_error:
                logger.debug(f"Could not log MCP call to MLflow: {mlflow_error}")
                
        except Exception as e:
            logger.warning(f"Failed to log MCP call: {e}")
    
    @staticmethod
    def log_rag_call(
        query: str,
        top_k: int,
        filters: Optional[Dict[str, Any]],
        result: Any,
        duration_ms: float,
        agent_id: Optional[str] = None,
        session_id: Optional[str] = None,
        call_type: str = "query",  # "query" or "search"
        error: Optional[Exception] = None,
    ) -> None:
        """
        Log a RAG/Knowledge Base call with full details.
        
        Args:
            query: Search query
            top_k: Number of results requested
            filters: Optional filters
            result: RAG response/result
            duration_ms: Call duration in milliseconds
            agent_id: Optional agent ID
            session_id: Optional session ID
            call_type: "query" (with LLM) or "search" (semantic only)
            error: Optional error if call failed
        """
        try:
            # Clean all data before logging
            cleaned_query = sanitize_for_encoding(query, encoding='utf-8')
            cleaned_filters = clean_dict_for_mlflow(filters) if filters else None
            cleaned_result = clean_dict_for_mlflow(result) if isinstance(result, (dict, list)) else result
            
            # Build log data
            log_data = {
                "type": "rag_call",
                "call_type": call_type,
                "query": cleaned_query,
                "top_k": top_k,
                "filters": cleaned_filters,
                "result": cleaned_result,
                "duration_ms": duration_ms,
                "timestamp": datetime.utcnow().isoformat(),
                "success": error is None,
            }
            
            if agent_id:
                log_data["agent_id"] = agent_id
            if session_id:
                log_data["session_id"] = session_id
            if error:
                log_data["error"] = sanitize_for_encoding(str(error), encoding='utf-8')
                log_data["error_type"] = type(error).__name__
            
            # Extract result metrics if available
            if isinstance(result, dict):
                sources_count = len(result.get("sources", [])) if result.get("sources") else 0
                confidence = result.get("confidence", 0.0)
                log_data["sources_count"] = sources_count
                log_data["confidence"] = confidence
            
            # Log to regular logger
            logger.info(f"[RAG Call] {call_type} - Query: '{cleaned_query[:50]}...' - Duration: {duration_ms:.2f}ms - Success: {error is None}")
            if isinstance(result, dict) and "sources" in result:
                logger.info(f"[RAG Call] {call_type} - Found {len(result.get('sources', []))} sources")
            
            # Try to log to MLflow if available
            try:
                from services.shared.mlflow_config import is_mlflow_enabled
                if is_mlflow_enabled():
                    import mlflow
                    with mlflow.start_run(nested=True, run_name=f"rag_{call_type}") as run:
                        mlflow.log_params({
                            "call_type": "rag",
                            "rag_operation": call_type,
                            "query": cleaned_query[:200],  # Truncate long queries
                            "top_k": str(top_k),
                            "agent_id": sanitize_for_encoding(str(agent_id)) if agent_id else "none",
                        })
                        mlflow.log_metrics({
                            "duration_ms": duration_ms,
                            "success": 1.0 if error is None else 0.0,
                            "sources_count": sources_count if isinstance(result, dict) and "sources" in result else 0,
                            "confidence": confidence if isinstance(result, dict) and "confidence" in result else 0.0,
                        })
                        mlflow.log_text(
                            json.dumps(log_data, indent=2, default=str),
                            "rag_call_details.json"
                        )
            except Exception as mlflow_error:
                logger.debug(f"Could not log RAG call to MLflow: {mlflow_error}")
                
        except Exception as e:
            logger.warning(f"Failed to log RAG call: {e}")
    
    @staticmethod
    def log_knowledge_base_call(
        query: str,
        top_k: int,
        filters: Optional[Dict[str, Any]],
        result: Any,
        duration_ms: float,
        agent_id: Optional[str] = None,
        session_id: Optional[str] = None,
        error: Optional[Exception] = None,
    ) -> None:
        """
        Log a knowledge base call (wrapper around RAG call logging).
        
        This is an alias for log_rag_call for consistency.
        """
        CallLogger.log_rag_call(
            query=query,
            top_k=top_k,
            filters=filters,
            result=result,
            duration_ms=duration_ms,
            agent_id=agent_id,
            session_id=session_id,
            call_type="knowledge_base",
            error=error,
        )
