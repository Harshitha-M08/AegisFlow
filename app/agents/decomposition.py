"""
Decomposition Agent - Query planning and subtask generation.

Core responsibilities:
- Classify query type (FACTUAL, REASONING, etc.)
- Generate subtasks with dependencies
- Build task dependency graph
"""

from typing import List, Dict, Any
from app.agents.base import BaseAgent
from app.schemas.shared_context import SharedContext, Subtask, TaskType
from app.logging.structured_logger import get_logger

logger = get_logger(__name__)


class DecompositionAgent(BaseAgent):
    """Query decomposition and planning."""
    
    def __init__(self, token_budget: int = 2000, llm_client=None):
        super().__init__("decomposition", token_budget)
        self.llm_client = llm_client
    
    async def execute(self, context: SharedContext) -> SharedContext:
        """Decompose query into subtasks."""
        logger.info("decomposition_started", job_id=context.job_id)
        
        # Classify query type
        query_type = self._classify_query(context.user_query)
        
        # Generate subtasks based on type
        subtasks = self._generate_subtasks(context.user_query, query_type)
        
        # Build dependency graph
        dependency_graph = self._build_dependency_graph(subtasks)
        
        # Update context
        context.subtasks.extend(subtasks)
        context.task_graph = dependency_graph
        
        logger.info(
            "decomposition_completed",
            job_id=context.job_id,
            subtask_count=len(subtasks)
        )
        
        return context
    
    def _classify_query(self, query: str) -> str:
        """Classify query type."""
        query_lower = query.lower()
        
        # Check for reasoning patterns
        reasoning_keywords = ["why", "how", "compare", "explain"]
        if any(keyword in query_lower for keyword in reasoning_keywords):
            return "REASONING"
        
        return "FACTUAL_QA"
    
    def _generate_subtasks(self, query: str, query_type: str) -> List[Subtask]:
        """Generate subtasks for the query."""
        subtasks = []
        
        if query_type == "REASONING":
            # For reasoning queries: analyze components and compare
            subtasks = [
                Subtask(
                    id="sub_1",
                    task="Retrieve information about first component",
                    task_type="RETRIEVE",
                    dependencies=[],
                    status="READY"
                ),
                Subtask(
                    id="sub_2",
                    task="Retrieve information about second component",
                    task_type="RETRIEVE",
                    dependencies=[],
                    status="READY"
                ),
                Subtask(
                    id="sub_3",
                    task="Compare and synthesize findings",
                    task_type="SYNTHESIZE",
                    dependencies=["sub_1", "sub_2"],
                    status="PENDING"
                )
            ]
        else:
            # For factual queries: direct retrieval
            subtasks = [
                Subtask(
                    id="sub_1",
                    task=f"Retrieve information about: {query}",
                    task_type="RETRIEVE",
                    dependencies=[],
                    status="READY"
                )
            ]
        
        return subtasks
    
    def _build_dependency_graph(self, subtasks: List[Subtask]) -> Dict[str, Any]:
        """Build task dependency graph."""
        graph = {}
        
        for task in subtasks:
            graph[task.id] = {
                "task": task.task,
                "dependencies": task.dependencies,
                "ready": len(task.dependencies) == 0
            }
        
