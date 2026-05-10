"""Tests for database models."""

from datetime import datetime
from app.db.models import Job, Trace, ToolCall, EvalRun


def test_job_model_creation(test_db):
    """Test Job model creation."""
    job = Job(
        id="job-1",
        user_query="What is AI?",
        status="pending",
        model_used="gpt-4",
        prompt_version="v1.0"
    )
    
    test_db.add(job)
    test_db.commit()
    
    retrieved = test_db.query(Job).filter(Job.id == "job-1").first()
    assert retrieved is not None
    assert retrieved.user_query == "What is AI?"


def test_trace_model_with_job_relationship(test_db):
    """Test Trace model and Job relationship."""
    job = Job(
        id="job-2",
        user_query="Test query",
        status="processing"
    )
    test_db.add(job)
    test_db.commit()
    
    trace = Trace(
        id="trace-1",
        job_id="job-2",
        sequence_number=1,
        event_type="agent_invoked",
        agent_id="test_agent",
        latency_ms=100.5,
        tokens_consumed=500
    )
    test_db.add(trace)
    test_db.commit()
    
    retrieved_trace = test_db.query(Trace).filter(Trace.id == "trace-1").first()
    assert retrieved_trace.job_id == "job-2"
    assert retrieved_trace.agent_id == "test_agent"


def test_eval_run_creation(test_db):
    """Test EvalRun model creation."""
    eval_run = EvalRun(
        id="eval-1",
        eval_case_id="baseline_001",
        eval_category="baseline",
        query="What is machine learning?",
        system_output="Machine learning is a subset of AI..."
    )
    
    test_db.add(eval_run)
    test_db.commit()
    
    retrieved = test_db.query(EvalRun).filter(EvalRun.id == "eval-1").first()
    assert retrieved.eval_category == "baseline"
