"""
Intellibooks Studio - Document Processing DAG

This DAG handles batch document processing including:
- Document ingestion
- Entity extraction
- Knowledge graph updates
- Summary generation
"""

from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.empty import EmptyOperator
from airflow.utils.task_group import TaskGroup
import requests
import os
import json
import logging

logger = logging.getLogger(__name__)

# Configuration
RAG_SERVICE_URL = os.getenv("INTELLIBOOKS_RAG_URL", "http://localhost:8002")

default_args = {
    "owner": "intellibooks",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 3,
    "retry_delay": timedelta(minutes=5),
}


def check_rag_service_health(**context):
    """Check if RAG service is available."""
    try:
        response = requests.get(f"{RAG_SERVICE_URL}/health", timeout=10)
        response.raise_for_status()
        health_data = response.json()
        logger.info(f"RAG Service health: {health_data}")
        return health_data["status"] == "healthy"
    except Exception as e:
        logger.error(f"RAG service health check failed: {e}")
        raise


def process_pending_documents(**context):
    """Process documents that are pending in the queue."""
    try:
        # Get pending documents from database
        response = requests.get(
            f"{RAG_SERVICE_URL}/api/rag/documents",
            params={"status": "pending"},
            timeout=30
        )
        response.raise_for_status()
        documents = response.json().get("documents", [])

        logger.info(f"Found {len(documents)} pending documents")

        processed = []
        failed = []

        for doc in documents:
            try:
                # Trigger processing
                process_response = requests.post(
                    f"{RAG_SERVICE_URL}/api/rag/process/{doc['document_id']}",
                    timeout=120
                )
                if process_response.ok:
                    processed.append(doc["document_id"])
                else:
                    failed.append(doc["document_id"])
            except Exception as e:
                logger.error(f"Failed to process document {doc['document_id']}: {e}")
                failed.append(doc["document_id"])

        context["task_instance"].xcom_push(key="processed_count", value=len(processed))
        context["task_instance"].xcom_push(key="failed_count", value=len(failed))

        return {"processed": len(processed), "failed": len(failed)}
    except Exception as e:
        logger.error(f"Error processing pending documents: {e}")
        raise


def extract_entities_batch(**context):
    """Extract entities from recently processed documents."""
    try:
        response = requests.get(
            f"{RAG_SERVICE_URL}/api/rag/documents",
            params={"status": "ready", "limit": 50},
            timeout=30
        )
        response.raise_for_status()
        documents = response.json().get("documents", [])

        logger.info(f"Extracting entities from {len(documents)} documents")

        for doc in documents:
            try:
                requests.post(
                    f"{RAG_SERVICE_URL}/api/rag/extract-entities/{doc['document_id']}",
                    timeout=300
                )
            except Exception as e:
                logger.warning(f"Entity extraction failed for {doc['document_id']}: {e}")

        return {"documents_processed": len(documents)}
    except Exception as e:
        logger.error(f"Error in batch entity extraction: {e}")
        raise


def update_knowledge_graph(**context):
    """Update the knowledge graph with new entities."""
    try:
        response = requests.post(
            f"{RAG_SERVICE_URL}/api/rag/graph/rebuild",
            timeout=600
        )
        if response.ok:
            result = response.json()
            logger.info(f"Knowledge graph updated: {result}")
            return result
        else:
            logger.warning(f"Knowledge graph update returned: {response.status_code}")
            return {"status": "partial"}
    except Exception as e:
        logger.error(f"Error updating knowledge graph: {e}")
        # Don't raise - graph update is optional
        return {"status": "failed", "error": str(e)}


def generate_summaries_batch(**context):
    """Generate summaries for documents without summaries."""
    try:
        response = requests.get(
            f"{RAG_SERVICE_URL}/api/rag/documents",
            params={"needs_summary": True, "limit": 20},
            timeout=30
        )
        response.raise_for_status()
        documents = response.json().get("documents", [])

        logger.info(f"Generating summaries for {len(documents)} documents")

        for doc in documents:
            try:
                requests.post(
                    f"{RAG_SERVICE_URL}/api/rag/document-summary",
                    json={"document_id": doc["document_id"]},
                    timeout=120
                )
            except Exception as e:
                logger.warning(f"Summary generation failed for {doc['document_id']}: {e}")

        return {"documents_processed": len(documents)}
    except Exception as e:
        logger.error(f"Error in batch summary generation: {e}")
        raise


def cleanup_old_data(**context):
    """Clean up old temporary data and expired documents."""
    try:
        # Clean up documents older than 90 days
        cutoff_date = (datetime.now() - timedelta(days=90)).isoformat()

        response = requests.post(
            f"{RAG_SERVICE_URL}/api/rag/cleanup",
            json={"before_date": cutoff_date},
            timeout=120
        )

        if response.ok:
            result = response.json()
            logger.info(f"Cleanup completed: {result}")
            return result
        return {"status": "no_cleanup_needed"}
    except Exception as e:
        logger.warning(f"Cleanup failed (non-critical): {e}")
        return {"status": "failed", "error": str(e)}


def report_metrics(**context):
    """Report processing metrics."""
    try:
        ti = context["task_instance"]
        processed = ti.xcom_pull(task_ids="process_documents", key="processed_count") or 0
        failed = ti.xcom_pull(task_ids="process_documents", key="failed_count") or 0

        metrics = {
            "timestamp": datetime.now().isoformat(),
            "documents_processed": processed,
            "documents_failed": failed,
            "dag_run_id": context["run_id"],
        }

        logger.info(f"Processing metrics: {json.dumps(metrics)}")

        # Could send to monitoring system here
        return metrics
    except Exception as e:
        logger.error(f"Error reporting metrics: {e}")
        return {"error": str(e)}


# Document Processing DAG
with DAG(
    dag_id="document_processing",
    default_args=default_args,
    description="Process pending documents and update knowledge graph",
    schedule_interval="*/15 * * * *",  # Every 15 minutes
    start_date=datetime(2024, 1, 1),
    catchup=False,
    tags=["intellibooks", "documents", "processing"],
) as dag:

    start = EmptyOperator(task_id="start")
    end = EmptyOperator(task_id="end")

    health_check = PythonOperator(
        task_id="health_check",
        python_callable=check_rag_service_health,
    )

    process_documents = PythonOperator(
        task_id="process_documents",
        python_callable=process_pending_documents,
    )

    with TaskGroup("entity_processing") as entity_group:
        extract_entities = PythonOperator(
            task_id="extract_entities",
            python_callable=extract_entities_batch,
        )

        update_graph = PythonOperator(
            task_id="update_graph",
            python_callable=update_knowledge_graph,
        )

        extract_entities >> update_graph

    generate_summaries = PythonOperator(
        task_id="generate_summaries",
        python_callable=generate_summaries_batch,
    )

    report = PythonOperator(
        task_id="report_metrics",
        python_callable=report_metrics,
    )

    # DAG flow
    start >> health_check >> process_documents >> [entity_group, generate_summaries] >> report >> end


# Daily Cleanup DAG
with DAG(
    dag_id="daily_cleanup",
    default_args=default_args,
    description="Daily cleanup of old data and expired documents",
    schedule_interval="0 2 * * *",  # 2 AM daily
    start_date=datetime(2024, 1, 1),
    catchup=False,
    tags=["intellibooks", "maintenance", "cleanup"],
) as cleanup_dag:

    cleanup_start = EmptyOperator(task_id="start")
    cleanup_end = EmptyOperator(task_id="end")

    cleanup_task = PythonOperator(
        task_id="cleanup_old_data",
        python_callable=cleanup_old_data,
    )

    cleanup_start >> cleanup_task >> cleanup_end
