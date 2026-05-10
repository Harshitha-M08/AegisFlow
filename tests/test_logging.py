"""Tests for structured logging."""

from app.logging.structured_logger import ExecutionLogger, get_logger


def test_execution_logger_creation():
    """Test ExecutionLogger initialization."""
    logger = get_logger(__name__)
    exec_logger = ExecutionLogger("job-123", logger)
    
    assert exec_logger.job_id == "job-123"
    assert exec_logger.logger is not None


def test_logger_method_existence():
    """Test that logger has required methods."""
    logger = get_logger(__name__)
    exec_logger = ExecutionLogger("job-123", logger)
    
    # Just verify methods exist and can be called
    exec_logger.log_agent_invocation(
        agent_id="test_agent",
        input_data={"query": "test"},
        confidence=0.9
    )
    
    exec_logger.log_tool_call(
        tool_name="test_tool",
        latency_ms=100.5,
        status="success"
    )
    
    exec_logger.log_critique_decision(
        claims_reviewed=5,
        hallucination_count=0,
        contradiction_count=0
    )
    
    exec_logger.log_policy_violation(
        violation_type="test_violation",
        description="Test description",
        severity="low"
    )
