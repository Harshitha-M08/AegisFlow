"""Tests for shared context and budget management."""

from app.schemas.shared_context import SharedContext, OrchestrationState, TaskType, Subtask
from app.context.budget import ContextBudgetManager


def test_shared_context_initialization():
    """Test SharedContext initialization."""
    context = SharedContext(
        job_id="test-job-1",
        user_query="What is AI?"
    )
    assert context.job_id == "test-job-1"
    assert context.user_query == "What is AI?"
    assert context.orchestration_state == OrchestrationState.PENDING


def test_subtask_creation():
    """Test subtask creation."""
    subtask = Subtask(
        id="subtask-1",
        description="Retrieve information about AI",
        task_type=TaskType.FACTUAL_QA,
        dependencies=[]
    )
    assert subtask.id == "subtask-1"
    assert subtask.task_type == TaskType.FACTUAL_QA


def test_context_budget_allocation():
    """Test context budget allocation."""
    budget = ContextBudgetManager(
        total_budget=10000,
        per_agent_limit=3000
    )
    
    # Allocate successfully
    assert budget.allocate_to_agent("agent-1", 2000) is True
    assert budget.agent_usage["agent-1"] == 2000
    
    # Allocate more to same agent
    assert budget.allocate_to_agent("agent-1", 500) is True
    assert budget.agent_usage["agent-1"] == 2500
    
    # Exceed per-agent limit
    assert budget.allocate_to_agent("agent-1", 1000) is False


def test_context_budget_overflow():
    """Test total budget overflow."""
    budget = ContextBudgetManager(
        total_budget=5000,
        per_agent_limit=3000
    )
    
    assert budget.allocate_to_agent("agent-1", 3000) is True
    assert budget.allocate_to_agent("agent-2", 2500) is False  # Would exceed total


def test_compression_threshold():
    """Test compression threshold detection."""
    budget = ContextBudgetManager(
        total_budget=1000,
        compression_threshold=0.85
    )
    
    budget.total_used = 850  # 85% usage
    assert budget.should_compress() is True
    
    budget.total_used = 800  # 80% usage
    assert budget.should_compress() is False
