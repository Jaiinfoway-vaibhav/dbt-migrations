"""Airflow MCP Server - Integration with Apache Airflow for pipeline orchestration.

This server provides tools for managing Airflow DAGs, triggering runs,
monitoring status, and retrieving logs.
"""

import json
import logging
import os
from datetime import datetime
from typing import Any, Optional

import httpx

from .base import BaseMCPServer, create_tool_schema

logger = logging.getLogger(__name__)


class AirflowMCPServer(BaseMCPServer):
    """MCP Server for Apache Airflow integration."""

    name = "airflow-mcp"
    description = "Apache Airflow integration for pipeline orchestration, DAG management, and monitoring"
    version = "1.0.0"

    def __init__(self):
        super().__init__()
        # Airflow connection settings
        self.airflow_url = os.getenv("AIRFLOW_URL", "http://localhost:8085")
        self.airflow_username = os.getenv("AIRFLOW_USERNAME", "admin")
        self.airflow_password = os.getenv("AIRFLOW_PASSWORD", "admin")
        self.timeout = 30.0

    def _get_client(self) -> httpx.AsyncClient:
        """Get HTTP client with authentication."""
        return httpx.AsyncClient(
            base_url=self.airflow_url,
            auth=(self.airflow_username, self.airflow_password),
            timeout=self.timeout,
        )

    @property
    def tools(self) -> list[dict[str, Any]]:
        """Return list of Airflow tools."""
        return [
            create_tool_schema(
                name="list_dags",
                description="List all available DAGs in Airflow",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "limit": {"type": "integer", "description": "Maximum number of DAGs to return", "default": 100},
                    "only_active": {"type": "boolean", "description": "Only return active DAGs", "default": False},
                    "tags": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Filter DAGs by tags"
                    },
                },
                required=["user_id"]
            ),
            create_tool_schema(
                name="get_dag",
                description="Get details of a specific DAG",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "dag_id": {"type": "string", "description": "The DAG ID"},
                },
                required=["user_id", "dag_id"]
            ),
            create_tool_schema(
                name="trigger_dag",
                description="Trigger a DAG run with optional configuration",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "dag_id": {"type": "string", "description": "The DAG ID to trigger"},
                    "conf": {
                        "type": "object",
                        "description": "Configuration to pass to the DAG run"
                    },
                    "dag_run_id": {"type": "string", "description": "Optional custom run ID"},
                    "logical_date": {"type": "string", "description": "Logical date for the run (ISO format)"},
                },
                required=["user_id", "dag_id"]
            ),
            create_tool_schema(
                name="get_dag_run",
                description="Get the status and details of a specific DAG run",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "dag_id": {"type": "string", "description": "The DAG ID"},
                    "dag_run_id": {"type": "string", "description": "The DAG run ID"},
                },
                required=["user_id", "dag_id", "dag_run_id"]
            ),
            create_tool_schema(
                name="list_dag_runs",
                description="List DAG runs for a specific DAG",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "dag_id": {"type": "string", "description": "The DAG ID"},
                    "limit": {"type": "integer", "description": "Maximum number of runs to return", "default": 25},
                    "state": {
                        "type": "string",
                        "description": "Filter by state",
                        "enum": ["queued", "running", "success", "failed"]
                    },
                },
                required=["user_id", "dag_id"]
            ),
            create_tool_schema(
                name="get_task_instances",
                description="Get task instances for a DAG run",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "dag_id": {"type": "string", "description": "The DAG ID"},
                    "dag_run_id": {"type": "string", "description": "The DAG run ID"},
                },
                required=["user_id", "dag_id", "dag_run_id"]
            ),
            create_tool_schema(
                name="get_task_logs",
                description="Get logs for a specific task instance",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "dag_id": {"type": "string", "description": "The DAG ID"},
                    "dag_run_id": {"type": "string", "description": "The DAG run ID"},
                    "task_id": {"type": "string", "description": "The task ID"},
                    "task_try_number": {"type": "integer", "description": "The task try number", "default": 1},
                },
                required=["user_id", "dag_id", "dag_run_id", "task_id"]
            ),
            create_tool_schema(
                name="pause_dag",
                description="Pause a DAG to prevent new runs from being scheduled",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "dag_id": {"type": "string", "description": "The DAG ID to pause"},
                },
                required=["user_id", "dag_id"]
            ),
            create_tool_schema(
                name="unpause_dag",
                description="Unpause a DAG to allow new runs to be scheduled",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "dag_id": {"type": "string", "description": "The DAG ID to unpause"},
                },
                required=["user_id", "dag_id"]
            ),
            create_tool_schema(
                name="clear_dag_run",
                description="Clear a DAG run to allow it to be re-run",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "dag_id": {"type": "string", "description": "The DAG ID"},
                    "dag_run_id": {"type": "string", "description": "The DAG run ID to clear"},
                    "dry_run": {"type": "boolean", "description": "Only simulate the clear", "default": False},
                },
                required=["user_id", "dag_id", "dag_run_id"]
            ),
            create_tool_schema(
                name="get_dag_source",
                description="Get the source code of a DAG file",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "dag_id": {"type": "string", "description": "The DAG ID"},
                },
                required=["user_id", "dag_id"]
            ),
            create_tool_schema(
                name="set_dag_run_note",
                description="Set a note on a DAG run for documentation",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "dag_id": {"type": "string", "description": "The DAG ID"},
                    "dag_run_id": {"type": "string", "description": "The DAG run ID"},
                    "note": {"type": "string", "description": "The note to set"},
                },
                required=["user_id", "dag_id", "dag_run_id", "note"]
            ),
            create_tool_schema(
                name="get_import_errors",
                description="Get any DAG import errors",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                },
                required=["user_id"]
            ),
            create_tool_schema(
                name="get_health",
                description="Get Airflow health status",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                },
                required=["user_id"]
            ),
            create_tool_schema(
                name="set_variable",
                description="Set an Airflow variable",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "key": {"type": "string", "description": "Variable key"},
                    "value": {"type": "string", "description": "Variable value"},
                    "description": {"type": "string", "description": "Variable description"},
                },
                required=["user_id", "key", "value"]
            ),
            create_tool_schema(
                name="get_variable",
                description="Get an Airflow variable",
                properties={
                    "user_id": {"type": "string", "description": "User ID for authentication"},
                    "key": {"type": "string", "description": "Variable key"},
                },
                required=["user_id", "key"]
            ),
        ]

    async def handle_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Route tool calls to appropriate handlers."""
        handlers = {
            "list_dags": self._list_dags,
            "get_dag": self._get_dag,
            "trigger_dag": self._trigger_dag,
            "get_dag_run": self._get_dag_run,
            "list_dag_runs": self._list_dag_runs,
            "get_task_instances": self._get_task_instances,
            "get_task_logs": self._get_task_logs,
            "pause_dag": self._pause_dag,
            "unpause_dag": self._unpause_dag,
            "clear_dag_run": self._clear_dag_run,
            "get_dag_source": self._get_dag_source,
            "set_dag_run_note": self._set_dag_run_note,
            "get_import_errors": self._get_import_errors,
            "get_health": self._get_health,
            "set_variable": self._set_variable,
            "get_variable": self._get_variable,
        }

        handler = handlers.get(tool_name)
        if not handler:
            return {"error": f"Unknown tool: {tool_name}"}

        try:
            return await handler(**arguments)
        except httpx.ConnectError:
            return {"error": f"Cannot connect to Airflow at {self.airflow_url}. Is Airflow running?"}
        except httpx.HTTPStatusError as e:
            return {"error": f"HTTP error: {e.response.status_code} - {e.response.text}"}
        except Exception as e:
            logger.exception(f"Error executing {tool_name}: {e}")
            return {"error": str(e)}

    async def _list_dags(
        self,
        user_id: str,
        limit: int = 100,
        only_active: bool = False,
        tags: list[str] = None,
        **kwargs
    ) -> dict[str, Any]:
        """List all DAGs."""
        async with self._get_client() as client:
            params = {"limit": limit}
            if only_active:
                params["only_active"] = "true"
            if tags:
                params["tags"] = tags

            response = await client.get("/api/v1/dags", params=params)
            response.raise_for_status()
            
            data = response.json()
            dags = data.get("dags", [])
            
            # Simplify the response
            simplified = []
            for dag in dags:
                simplified.append({
                    "dag_id": dag.get("dag_id"),
                    "description": dag.get("description"),
                    "is_paused": dag.get("is_paused"),
                    "is_active": dag.get("is_active"),
                    "tags": [t.get("name") for t in dag.get("tags", [])],
                    "schedule_interval": dag.get("schedule_interval", {}).get("value") if dag.get("schedule_interval") else None,
                    "last_parsed_time": dag.get("last_parsed_time"),
                })

            return {
                "dags": simplified,
                "total_entries": data.get("total_entries", len(simplified)),
            }

    async def _get_dag(self, user_id: str, dag_id: str, **kwargs) -> dict[str, Any]:
        """Get DAG details."""
        async with self._get_client() as client:
            response = await client.get(f"/api/v1/dags/{dag_id}")
            response.raise_for_status()
            return response.json()

    async def _trigger_dag(
        self,
        user_id: str,
        dag_id: str,
        conf: dict = None,
        dag_run_id: str = None,
        logical_date: str = None,
        **kwargs
    ) -> dict[str, Any]:
        """Trigger a DAG run."""
        async with self._get_client() as client:
            payload = {}
            if conf:
                payload["conf"] = conf
            if dag_run_id:
                payload["dag_run_id"] = dag_run_id
            if logical_date:
                payload["logical_date"] = logical_date

            response = await client.post(
                f"/api/v1/dags/{dag_id}/dagRuns",
                json=payload
            )
            response.raise_for_status()
            
            result = response.json()
            
            logger.info(f"Triggered DAG: {dag_id}, Run ID: {result.get('dag_run_id')}")
            
            return {
                "success": True,
                "dag_id": result.get("dag_id"),
                "dag_run_id": result.get("dag_run_id"),
                "state": result.get("state"),
                "logical_date": result.get("logical_date"),
                "execution_date": result.get("execution_date"),
                "start_date": result.get("start_date"),
                "message": f"DAG '{dag_id}' triggered successfully"
            }

    async def _get_dag_run(
        self,
        user_id: str,
        dag_id: str,
        dag_run_id: str,
        **kwargs
    ) -> dict[str, Any]:
        """Get DAG run details."""
        async with self._get_client() as client:
            response = await client.get(
                f"/api/v1/dags/{dag_id}/dagRuns/{dag_run_id}"
            )
            response.raise_for_status()
            
            data = response.json()
            
            return {
                "dag_id": data.get("dag_id"),
                "dag_run_id": data.get("dag_run_id"),
                "state": data.get("state"),
                "logical_date": data.get("logical_date"),
                "start_date": data.get("start_date"),
                "end_date": data.get("end_date"),
                "external_trigger": data.get("external_trigger"),
                "conf": data.get("conf"),
                "note": data.get("note"),
            }

    async def _list_dag_runs(
        self,
        user_id: str,
        dag_id: str,
        limit: int = 25,
        state: str = None,
        **kwargs
    ) -> dict[str, Any]:
        """List DAG runs."""
        async with self._get_client() as client:
            params = {"limit": limit, "order_by": "-start_date"}
            if state:
                params["state"] = state

            response = await client.get(
                f"/api/v1/dags/{dag_id}/dagRuns",
                params=params
            )
            response.raise_for_status()
            
            data = response.json()
            runs = data.get("dag_runs", [])
            
            simplified = []
            for run in runs:
                simplified.append({
                    "dag_run_id": run.get("dag_run_id"),
                    "state": run.get("state"),
                    "start_date": run.get("start_date"),
                    "end_date": run.get("end_date"),
                    "logical_date": run.get("logical_date"),
                    "external_trigger": run.get("external_trigger"),
                })

            return {
                "dag_runs": simplified,
                "total_entries": data.get("total_entries", len(simplified)),
            }

    async def _get_task_instances(
        self,
        user_id: str,
        dag_id: str,
        dag_run_id: str,
        **kwargs
    ) -> dict[str, Any]:
        """Get task instances for a DAG run."""
        async with self._get_client() as client:
            response = await client.get(
                f"/api/v1/dags/{dag_id}/dagRuns/{dag_run_id}/taskInstances"
            )
            response.raise_for_status()
            
            data = response.json()
            tasks = data.get("task_instances", [])
            
            simplified = []
            for task in tasks:
                simplified.append({
                    "task_id": task.get("task_id"),
                    "state": task.get("state"),
                    "start_date": task.get("start_date"),
                    "end_date": task.get("end_date"),
                    "duration": task.get("duration"),
                    "try_number": task.get("try_number"),
                    "operator": task.get("operator"),
                })

            return {
                "task_instances": simplified,
                "total": len(simplified),
            }

    async def _get_task_logs(
        self,
        user_id: str,
        dag_id: str,
        dag_run_id: str,
        task_id: str,
        task_try_number: int = 1,
        **kwargs
    ) -> dict[str, Any]:
        """Get task logs."""
        async with self._get_client() as client:
            response = await client.get(
                f"/api/v1/dags/{dag_id}/dagRuns/{dag_run_id}/taskInstances/{task_id}/logs/{task_try_number}",
                headers={"Accept": "application/json"}
            )
            response.raise_for_status()
            
            # Try to parse as JSON first
            try:
                data = response.json()
                return {
                    "task_id": task_id,
                    "try_number": task_try_number,
                    "content": data.get("content", str(data)),
                }
            except json.JSONDecodeError:
                # Return as plain text
                return {
                    "task_id": task_id,
                    "try_number": task_try_number,
                    "content": response.text,
                }

    async def _pause_dag(self, user_id: str, dag_id: str, **kwargs) -> dict[str, Any]:
        """Pause a DAG."""
        async with self._get_client() as client:
            response = await client.patch(
                f"/api/v1/dags/{dag_id}",
                json={"is_paused": True}
            )
            response.raise_for_status()
            
            logger.info(f"Paused DAG: {dag_id}")
            
            return {
                "success": True,
                "dag_id": dag_id,
                "is_paused": True,
                "message": f"DAG '{dag_id}' paused successfully"
            }

    async def _unpause_dag(self, user_id: str, dag_id: str, **kwargs) -> dict[str, Any]:
        """Unpause a DAG."""
        async with self._get_client() as client:
            response = await client.patch(
                f"/api/v1/dags/{dag_id}",
                json={"is_paused": False}
            )
            response.raise_for_status()
            
            logger.info(f"Unpaused DAG: {dag_id}")
            
            return {
                "success": True,
                "dag_id": dag_id,
                "is_paused": False,
                "message": f"DAG '{dag_id}' unpaused successfully"
            }

    async def _clear_dag_run(
        self,
        user_id: str,
        dag_id: str,
        dag_run_id: str,
        dry_run: bool = False,
        **kwargs
    ) -> dict[str, Any]:
        """Clear a DAG run."""
        async with self._get_client() as client:
            response = await client.post(
                f"/api/v1/dags/{dag_id}/clearTaskInstances",
                json={
                    "dag_run_id": dag_run_id,
                    "dry_run": dry_run,
                    "reset_dag_runs": True,
                }
            )
            response.raise_for_status()
            
            data = response.json()
            
            return {
                "success": True,
                "dag_id": dag_id,
                "dag_run_id": dag_run_id,
                "dry_run": dry_run,
                "task_instances": data.get("task_instances", []),
                "message": f"DAG run '{dag_run_id}' cleared" + (" (dry run)" if dry_run else "")
            }

    async def _get_dag_source(self, user_id: str, dag_id: str, **kwargs) -> dict[str, Any]:
        """Get DAG source code."""
        async with self._get_client() as client:
            # First get the DAG to find the file location
            dag_response = await client.get(f"/api/v1/dags/{dag_id}")
            dag_response.raise_for_status()
            dag_data = dag_response.json()
            
            file_token = dag_data.get("file_token")
            
            if not file_token:
                return {"error": "Cannot retrieve DAG source - file token not available"}

            # Get the source
            response = await client.get(f"/api/v1/dagSources/{file_token}")
            response.raise_for_status()
            
            return {
                "dag_id": dag_id,
                "fileloc": dag_data.get("fileloc"),
                "content": response.text,
            }

    async def _set_dag_run_note(
        self,
        user_id: str,
        dag_id: str,
        dag_run_id: str,
        note: str,
        **kwargs
    ) -> dict[str, Any]:
        """Set a note on a DAG run."""
        async with self._get_client() as client:
            response = await client.patch(
                f"/api/v1/dags/{dag_id}/dagRuns/{dag_run_id}",
                json={"note": note}
            )
            response.raise_for_status()
            
            return {
                "success": True,
                "dag_id": dag_id,
                "dag_run_id": dag_run_id,
                "note": note,
                "message": "Note set successfully"
            }

    async def _get_import_errors(self, user_id: str, **kwargs) -> dict[str, Any]:
        """Get DAG import errors."""
        async with self._get_client() as client:
            response = await client.get("/api/v1/importErrors")
            response.raise_for_status()
            
            data = response.json()
            errors = data.get("import_errors", [])
            
            return {
                "import_errors": errors,
                "total": len(errors),
                "has_errors": len(errors) > 0,
            }

    async def _get_health(self, user_id: str, **kwargs) -> dict[str, Any]:
        """Get Airflow health status."""
        async with self._get_client() as client:
            response = await client.get("/api/v1/health")
            response.raise_for_status()
            
            data = response.json()
            
            return {
                "metadatabase": data.get("metadatabase", {}).get("status"),
                "scheduler": data.get("scheduler", {}).get("status"),
                "healthy": (
                    data.get("metadatabase", {}).get("status") == "healthy" and
                    data.get("scheduler", {}).get("status") == "healthy"
                ),
            }

    async def _set_variable(
        self,
        user_id: str,
        key: str,
        value: str,
        description: str = None,
        **kwargs
    ) -> dict[str, Any]:
        """Set an Airflow variable."""
        async with self._get_client() as client:
            payload = {
                "key": key,
                "value": value,
            }
            if description:
                payload["description"] = description

            # Try to update first, then create if not exists
            try:
                response = await client.patch(
                    f"/api/v1/variables/{key}",
                    json=payload
                )
                response.raise_for_status()
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 404:
                    # Create new variable
                    response = await client.post(
                        "/api/v1/variables",
                        json=payload
                    )
                    response.raise_for_status()
                else:
                    raise

            return {
                "success": True,
                "key": key,
                "message": f"Variable '{key}' set successfully"
            }

    async def _get_variable(self, user_id: str, key: str, **kwargs) -> dict[str, Any]:
        """Get an Airflow variable."""
        async with self._get_client() as client:
            response = await client.get(f"/api/v1/variables/{key}")
            response.raise_for_status()
            
            data = response.json()
            
            return {
                "key": data.get("key"),
                "value": data.get("value"),
                "description": data.get("description"),
            }


# Create server instance
server = AirflowMCPServer()
app = server.app

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("AIRFLOW_MCP_PORT", "8032"))
    uvicorn.run(app, host="0.0.0.0", port=port)
