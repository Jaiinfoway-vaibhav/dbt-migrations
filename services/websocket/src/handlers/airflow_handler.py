"""Airflow WebSocket Handler - Real-time DAG status updates.

This handler provides real-time updates for Airflow DAG runs,
pushing status changes to connected clients.
"""

import asyncio
import logging
import os
from datetime import datetime
from typing import Any, Dict, Optional, Set

import httpx
from fastapi import WebSocket

logger = logging.getLogger(__name__)


class AirflowWebSocketHandler:
    """Handles real-time Airflow status updates via WebSocket."""

    def __init__(self):
        self.airflow_url = os.getenv("AIRFLOW_URL", "http://localhost:8085")
        self.airflow_username = os.getenv("AIRFLOW_USERNAME", "admin")
        self.airflow_password = os.getenv("AIRFLOW_PASSWORD", "admin")
        
        # Active subscriptions: {session_id: {dag_id, dag_run_id}}
        self.subscriptions: Dict[str, Set[tuple]] = {}
        
        # WebSocket connections by session
        self.connections: Dict[str, WebSocket] = {}
        
        # Polling tasks
        self.polling_tasks: Dict[str, asyncio.Task] = {}
        
        # Polling interval in seconds
        self.poll_interval = 5

    def _get_auth(self) -> tuple:
        """Get authentication tuple."""
        return (self.airflow_username, self.airflow_password)

    async def subscribe_to_dag_run(
        self,
        session_id: str,
        dag_id: str,
        dag_run_id: str,
        websocket: WebSocket,
    ) -> Dict[str, Any]:
        """Subscribe to real-time updates for a DAG run.

        Args:
            session_id: Client session ID
            dag_id: DAG ID to monitor
            dag_run_id: DAG run ID to monitor
            websocket: WebSocket connection

        Returns:
            Subscription result
        """
        # Store connection
        self.connections[session_id] = websocket

        # Add subscription
        if session_id not in self.subscriptions:
            self.subscriptions[session_id] = set()
        
        subscription_key = (dag_id, dag_run_id)
        self.subscriptions[session_id].add(subscription_key)

        # Start polling if not already running
        task_key = f"{session_id}:{dag_id}:{dag_run_id}"
        if task_key not in self.polling_tasks:
            task = asyncio.create_task(
                self._poll_dag_run(session_id, dag_id, dag_run_id)
            )
            self.polling_tasks[task_key] = task

        logger.info(f"Subscribed to DAG run: {dag_id}/{dag_run_id} for session {session_id}")

        return {
            "success": True,
            "subscribed": True,
            "dag_id": dag_id,
            "dag_run_id": dag_run_id,
        }

    async def unsubscribe_from_dag_run(
        self,
        session_id: str,
        dag_id: str,
        dag_run_id: str,
    ) -> Dict[str, Any]:
        """Unsubscribe from DAG run updates.

        Args:
            session_id: Client session ID
            dag_id: DAG ID
            dag_run_id: DAG run ID

        Returns:
            Unsubscription result
        """
        subscription_key = (dag_id, dag_run_id)
        
        if session_id in self.subscriptions:
            self.subscriptions[session_id].discard(subscription_key)

        # Cancel polling task
        task_key = f"{session_id}:{dag_id}:{dag_run_id}"
        if task_key in self.polling_tasks:
            self.polling_tasks[task_key].cancel()
            del self.polling_tasks[task_key]

        logger.info(f"Unsubscribed from DAG run: {dag_id}/{dag_run_id}")

        return {
            "success": True,
            "unsubscribed": True,
            "dag_id": dag_id,
            "dag_run_id": dag_run_id,
        }

    async def unsubscribe_all(self, session_id: str):
        """Unsubscribe from all DAG run updates for a session.

        Args:
            session_id: Client session ID
        """
        if session_id in self.subscriptions:
            for dag_id, dag_run_id in list(self.subscriptions[session_id]):
                await self.unsubscribe_from_dag_run(session_id, dag_id, dag_run_id)
            del self.subscriptions[session_id]

        if session_id in self.connections:
            del self.connections[session_id]

    async def _poll_dag_run(
        self,
        session_id: str,
        dag_id: str,
        dag_run_id: str,
    ):
        """Poll Airflow for DAG run status updates.

        Args:
            session_id: Client session ID
            dag_id: DAG ID
            dag_run_id: DAG run ID
        """
        last_state = None
        last_task_states = {}

        while True:
            try:
                # Check if still subscribed
                if session_id not in self.subscriptions:
                    break
                if (dag_id, dag_run_id) not in self.subscriptions[session_id]:
                    break

                async with httpx.AsyncClient(
                    base_url=self.airflow_url,
                    auth=self._get_auth(),
                    timeout=10.0,
                ) as client:
                    # Get DAG run status
                    response = await client.get(
                        f"/api/v1/dags/{dag_id}/dagRuns/{dag_run_id}"
                    )
                    
                    if response.status_code != 200:
                        logger.warning(f"Failed to get DAG run status: {response.status_code}")
                        await asyncio.sleep(self.poll_interval)
                        continue

                    dag_run = response.json()
                    current_state = dag_run.get("state")

                    # Get task instances
                    tasks_response = await client.get(
                        f"/api/v1/dags/{dag_id}/dagRuns/{dag_run_id}/taskInstances"
                    )
                    
                    task_instances = []
                    if tasks_response.status_code == 200:
                        tasks_data = tasks_response.json()
                        task_instances = tasks_data.get("task_instances", [])

                    # Check for state changes
                    state_changed = current_state != last_state
                    
                    # Check for task state changes
                    current_task_states = {
                        t.get("task_id"): t.get("state")
                        for t in task_instances
                    }
                    tasks_changed = current_task_states != last_task_states

                    # Send update if there are changes
                    if state_changed or tasks_changed:
                        await self._send_update(
                            session_id,
                            {
                                "type": "airflow_dag_run_update",
                                "dag_id": dag_id,
                                "dag_run_id": dag_run_id,
                                "state": current_state,
                                "start_date": dag_run.get("start_date"),
                                "end_date": dag_run.get("end_date"),
                                "task_instances": [
                                    {
                                        "task_id": t.get("task_id"),
                                        "state": t.get("state"),
                                        "start_date": t.get("start_date"),
                                        "end_date": t.get("end_date"),
                                        "duration": t.get("duration"),
                                        "try_number": t.get("try_number"),
                                    }
                                    for t in task_instances
                                ],
                                "timestamp": datetime.utcnow().isoformat(),
                            }
                        )

                        last_state = current_state
                        last_task_states = current_task_states

                    # Stop polling if DAG run is complete
                    if current_state in ("success", "failed"):
                        logger.info(f"DAG run {dag_id}/{dag_run_id} completed with state: {current_state}")
                        
                        # Send final update
                        await self._send_update(
                            session_id,
                            {
                                "type": "airflow_dag_run_complete",
                                "dag_id": dag_id,
                                "dag_run_id": dag_run_id,
                                "state": current_state,
                                "timestamp": datetime.utcnow().isoformat(),
                            }
                        )
                        break

            except asyncio.CancelledError:
                logger.info(f"Polling cancelled for {dag_id}/{dag_run_id}")
                break
            except Exception as e:
                logger.exception(f"Error polling DAG run: {e}")

            await asyncio.sleep(self.poll_interval)

    async def _send_update(self, session_id: str, data: Dict[str, Any]):
        """Send update to WebSocket client.

        Args:
            session_id: Client session ID
            data: Data to send
        """
        websocket = self.connections.get(session_id)
        if websocket:
            try:
                await websocket.send_json(data)
            except Exception as e:
                logger.warning(f"Failed to send WebSocket update: {e}")
                # Remove broken connection
                await self.unsubscribe_all(session_id)

    async def get_dag_run_status(
        self,
        dag_id: str,
        dag_run_id: str,
    ) -> Dict[str, Any]:
        """Get current DAG run status (one-time, no subscription).

        Args:
            dag_id: DAG ID
            dag_run_id: DAG run ID

        Returns:
            DAG run status
        """
        try:
            async with httpx.AsyncClient(
                base_url=self.airflow_url,
                auth=self._get_auth(),
                timeout=10.0,
            ) as client:
                # Get DAG run
                response = await client.get(
                    f"/api/v1/dags/{dag_id}/dagRuns/{dag_run_id}"
                )
                
                if response.status_code != 200:
                    return {"error": f"Failed to get DAG run: {response.status_code}"}

                dag_run = response.json()

                # Get task instances
                tasks_response = await client.get(
                    f"/api/v1/dags/{dag_id}/dagRuns/{dag_run_id}/taskInstances"
                )
                
                task_instances = []
                if tasks_response.status_code == 200:
                    tasks_data = tasks_response.json()
                    task_instances = tasks_data.get("task_instances", [])

                return {
                    "dag_id": dag_id,
                    "dag_run_id": dag_run_id,
                    "state": dag_run.get("state"),
                    "start_date": dag_run.get("start_date"),
                    "end_date": dag_run.get("end_date"),
                    "task_instances": [
                        {
                            "task_id": t.get("task_id"),
                            "state": t.get("state"),
                            "start_date": t.get("start_date"),
                            "end_date": t.get("end_date"),
                            "duration": t.get("duration"),
                        }
                        for t in task_instances
                    ],
                }

        except Exception as e:
            logger.exception(f"Error getting DAG run status: {e}")
            return {"error": str(e)}


# Global handler instance
airflow_handler = AirflowWebSocketHandler()
