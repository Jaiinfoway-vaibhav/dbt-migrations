"""Airflow REST API Client for Migration Service.

Allows the migration service to interact with Airflow via REST API.
"""

import logging
import os
import requests
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class AirflowClient:
    """Client for interacting with Airflow REST API."""
    
    def __init__(
        self,
        base_url: str = None,
        username: str = None,
        password: str = None,
    ):
        # Use environment variables or defaults
        # Note: Airflow webserver is exposed on port 8085 in docker-compose.airflow.yml
        if base_url is None:
            base_url = os.environ.get("AIRFLOW_BASE_URL", "http://localhost:8085")
        if username is None:
            username = os.environ.get("AIRFLOW_USERNAME", "admin")
        if password is None:
            password = os.environ.get("AIRFLOW_PASSWORD", "admin")
        """Initialize Airflow Client.
        
        Args:
            base_url: Airflow webserver URL
            username: Airflow username
            password: Airflow password
        """
        self.base_url = base_url.rstrip("/")
        self.username = username
        self.password = password
        self.session = requests.Session()
        self.session.auth = (username, password)
    
    def trigger_dag(
        self,
        dag_id: str,
        conf: Optional[Dict[str, Any]] = None,
        run_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Trigger a DAG run.
        
        Args:
            dag_id: DAG ID
            conf: Optional configuration dict
            run_id: Optional run ID
            
        Returns:
            Trigger response
        """
        url = f"{self.base_url}/api/v1/dags/{dag_id}/dagRuns"
        
        payload = {}
        if conf:
            payload["conf"] = conf
        if run_id:
            payload["dag_run_id"] = run_id
        
        try:
            response = self.session.post(url, json=payload)
            response.raise_for_status()
            result = response.json()
            
            logger.info(f"✅ Triggered DAG: {dag_id}, Run ID: {result.get('dag_run_id')}")
            return result
            
        except Exception as e:
            logger.exception(f"Failed to trigger DAG {dag_id}: {e}")
            raise
    
    def get_dag_run(
        self,
        dag_id: str,
        dag_run_id: str,
    ) -> Dict[str, Any]:
        """Get DAG run status.
        
        Args:
            dag_id: DAG ID
            dag_run_id: DAG run ID
            
        Returns:
            DAG run information
        """
        url = f"{self.base_url}/api/v1/dags/{dag_id}/dagRuns/{dag_run_id}"
        
        try:
            response = self.session.get(url)
            response.raise_for_status()
            return response.json()
            
        except Exception as e:
            logger.exception(f"Failed to get DAG run {dag_run_id}: {e}")
            raise
    
    def get_dag_run_state(
        self,
        dag_id: str,
        dag_run_id: str,
    ) -> str:
        """Get DAG run state.
        
        Args:
            dag_id: DAG ID
            dag_run_id: DAG run ID
            
        Returns:
            DAG run state (queued, running, success, failed, etc.)
        """
        dag_run = self.get_dag_run(dag_id, dag_run_id)
        return dag_run.get("state", "unknown")
    
    def list_dag_runs(
        self,
        dag_id: str,
        limit: int = 10,
    ) -> list:
        """List DAG runs for a DAG.
        
        Args:
            dag_id: DAG ID
            limit: Maximum number of runs to return
            
        Returns:
            List of DAG runs
        """
        url = f"{self.base_url}/api/v1/dags/{dag_id}/dagRuns"
        params = {"limit": limit}
        
        try:
            response = self.session.get(url, params=params)
            response.raise_for_status()
            result = response.json()
            return result.get("dag_runs", [])
            
        except Exception as e:
            logger.exception(f"Failed to list DAG runs for {dag_id}: {e}")
            return []
    
    def delete_dag(
        self,
        dag_id: str,
    ) -> bool:
        """Delete a DAG.
        
        Args:
            dag_id: DAG ID
            
        Returns:
            True if successful
        """
        url = f"{self.base_url}/api/v1/dags/{dag_id}"
        
        try:
            response = self.session.delete(url)
            response.raise_for_status()
            logger.info(f"✅ Deleted DAG: {dag_id}")
            return True
            
        except Exception as e:
            logger.exception(f"Failed to delete DAG {dag_id}: {e}")
            return False
    
    def pause_dag(
        self,
        dag_id: str,
    ) -> bool:
        """Pause a DAG.
        
        Args:
            dag_id: DAG ID
            
        Returns:
            True if successful
        """
        url = f"{self.base_url}/api/v1/dags/{dag_id}"
        payload = {"is_paused": True}
        
        try:
            response = self.session.patch(url, json=payload)
            response.raise_for_status()
            logger.info(f"✅ Paused DAG: {dag_id}")
            return True
            
        except Exception as e:
            logger.exception(f"Failed to pause DAG {dag_id}: {e}")
            return False
    
    def unpause_dag(
        self,
        dag_id: str,
    ) -> bool:
        """Unpause a DAG.
        
        Args:
            dag_id: DAG ID
            
        Returns:
            True if successful
        """
        url = f"{self.base_url}/api/v1/dags/{dag_id}"
        payload = {"is_paused": False}
        
        try:
            response = self.session.patch(url, json=payload)
            response.raise_for_status()
            logger.info(f"✅ Unpaused DAG: {dag_id}")
            return True
            
        except Exception as e:
            logger.exception(f"Failed to unpause DAG {dag_id}: {e}")
            return False
    
    def list_dags(
        self,
        limit: int = 100,
        only_active: bool = False,
    ) -> list:
        """List all DAGs.
        
        Args:
            limit: Maximum number of DAGs to return
            only_active: If True, only return active (unpaused) DAGs
            
        Returns:
            List of DAGs
        """
        url = f"{self.base_url}/api/v1/dags"
        params = {"limit": limit}
        if only_active:
            params["only_active"] = "true"
        
        try:
            response = self.session.get(url, params=params)
            response.raise_for_status()
            result = response.json()
            return result.get("dags", [])
            
        except Exception as e:
            logger.exception(f"Failed to list DAGs: {e}")
            return []
    
    def get_dag(
        self,
        dag_id: str,
    ) -> dict:
        """Get details of a specific DAG.
        
        Args:
            dag_id: DAG ID
            
        Returns:
            DAG details
        """
        url = f"{self.base_url}/api/v1/dags/{dag_id}"
        
        try:
            response = self.session.get(url)
            response.raise_for_status()
            return response.json()
            
        except Exception as e:
            logger.exception(f"Failed to get DAG {dag_id}: {e}")
            return {}
    
    def get_task_instances(
        self,
        dag_id: str,
        dag_run_id: str,
    ) -> list:
        """Get task instances for a DAG run.
        
        Args:
            dag_id: DAG ID
            dag_run_id: DAG run ID
            
        Returns:
            List of task instances
        """
        url = f"{self.base_url}/api/v1/dags/{dag_id}/dagRuns/{dag_run_id}/taskInstances"
        
        try:
            response = self.session.get(url)
            response.raise_for_status()
            result = response.json()
            return result.get("task_instances", [])
            
        except Exception as e:
            logger.exception(f"Failed to get task instances for {dag_id}/{dag_run_id}: {e}")
            return []
