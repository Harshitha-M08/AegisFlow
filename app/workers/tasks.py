"""Celery worker configuration and tasks."""

from celery import Celery
import os

BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://redis:6379/1")
RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://redis:6379/2")

app = Celery(
    'aigov',
    broker=BROKER_URL,
    backend=RESULT_BACKEND
)

app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
)


@app.task(bind=True)
def orchestrate_query(self, job_id: str, query: str):
    """Long-running task for query orchestration."""
    # Placeholder - Phase 2 will implement orchestration logic
    return {
        "job_id": job_id,
        "status": "processing",
        "query": query
    }


@app.task
def evaluate_single_case(eval_case_id: str, system_output: str):
    """Evaluate a single test case."""
    # Placeholder - Phase 3 will implement evaluation logic
    return {
        "eval_id": eval_case_id,
        "status": "evaluated"
    }
