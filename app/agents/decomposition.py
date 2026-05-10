"""
Decomposition Agent - Query planning and subtask generation.

Core responsibilities:
- Classify query type (FACTUAL, REASONING, etc.)
- Generate subtasks with dependencies
- Build task dependency graph
"""

from enum import Enum
from typing import List, Dict, Any
from datetime import datetime
from dataclasses import dataclass, field

from app.agents.base import BaseAgent
from app.schemas.shared_context import SharedContext, Subtask, TaskType
from app.logging.structured_logger import get_logger

logger = get_logger(__name__)


class DecompositionAgent(BaseAgent):
    """Query decomposition and planning."""
    
    def __init__(self, agent_id: str = "decomposition", token_budget: int = 2000, llm_client=None):
        super().__init__(agent_id, token_budget)
        self.llm_client = llm_client
    
    async def execute(self, context: SharedContext) -> SharedContext:
        """Decompose query into subtasks."""
        
        logger.info("decomposition_started", job_id=context.job_id, query=context.user_query[:100])
        
        # Classify query type
        query_type = self._classify_query(context.user_query)
        
        # Generate subtasks based on type
        subtasks = self._generate_subtasks(context.user_query, query_type)
        
        # Build dependency graph
        dependency_graph = self._build_dependency_graph(subtasks)
        
        # Update context
        context.subtasks.extend(subtasks)
        context.task_dependency_graph = dependency_graph
        context.query_type = query_type
        
        logger.info(
            "decomposition_completed",
            job_id=context.job_id,
            subtask_count=len(subtasks),
            query_type=query_type
        )
        
        return context
    
    def _classify_query(self, query: str) -> str:
        """Classify query type."""
        query_lower = query.lower()
        
        # Check for reasoning patterns
        reasoning_keywords = ["why", "how", "compare", "explain", "what if", "cause"]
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
        
        return graph





















































































































        return graph                    }                "ready": len(subtask.dependencies) == 0                "dependencies": subtask.dependencies,                "task": subtask.description,            graph[subtask.id] = {        for subtask in subtasks:        graph = {}                """Build task dependency graph."""    def _build_dependencies(self, subtasks: List[Subtask]) -> dict:            return subtasks                    ]                )                    dependencies=[]                    task_type=TaskType.FACTUAL_QA,                    description=query,                    id="sub_1",                Subtask(            subtasks = [            # Single factual query        else:            ]                )                    dependencies=["sub_1", "sub_2"]                    task_type=TaskType.REASONING,                    description=f"Compare and synthesize: {query}",                    id="sub_3",                Subtask(                ),                    dependencies=[]                    task_type=TaskType.FACTUAL_QA,                    description=f"Retrieve information about second component of: {query}",                    id="sub_2",                Subtask(                ),                    dependencies=[]                    task_type=TaskType.FACTUAL_QA,                    description=f"Retrieve information about first component of: {query}",                    id="sub_1",                Subtask(            subtasks = [            # Compare requires multiple steps        if task_type == TaskType.REASONING:                subtasks = []                """Create subtasks from query."""    ) -> List[Subtask]:        task_type: TaskType        query: str,        self,    def _create_subtasks(            return TaskType.FACTUAL_QA                    return TaskType.FACTUAL_QA        if any(word in query_lower for word in ["what", "who", "when", "where"]):                    return TaskType.REASONING        if any(word in query_lower for word in ["why", "how", "explain"]):                    return TaskType.REASONING        if any(word in query_lower for word in ["compare", "difference", "versus", "vs"]):                query_lower = query.lower()                """Classify the type of query."""    def _classify_query_type(self, query: str) -> TaskType:            return context                )            task_type=task_type.value            subtasks=len(subtasks),            job_id=context.job_id,            "decomposition_completed",        logger.info(                context.task_graph = dependencies        context.subtasks.extend(subtasks)                dependencies = self._build_dependencies(subtasks)        # Build dependency graph                subtasks = self._create_subtasks(context.user_query, task_type)        # Break into subtasks                task_type = self._classify_query_type(context.user_query)        # Classify query type                logger.info("decomposition_started", job_id=context.job_id)                """Decompose query into subtasks."""    async def execute(self, context: SharedContext) -> SharedContext:            self.llm_client = llm_client        super().__init__("decomposition", token_budget)    def __init__(self, token_budget: int = 8000, llm_client=None):        """Task decomposition and planning."""class DecompositionAgent(BaseAgent):logger = get_logger(__name__)from app.logging.structured_logger import get_loggerfrom app.schemas.shared_context import SharedContext, Subtask, TaskTypefrom app.agents.base import BaseAgentfrom typing import List"""Breaks complex queries into simpler subtasks with dependencies.Decomposition Agent - Task planning and ambiguity assessment.Decomposition Agent - Break query into typed subtasks.

Responsibilities:
- Detect query ambiguity
- Split into subtasks
- Create dependency graph
- Generate execution plan
"""

from typing import List, Dict, Any
from datetime import datetime
from app.agents.base import BaseAgent
from app.schemas.shared_context import SharedContext, Subtask, TaskType
from app.logging.structured_logger import get_logger

logger = get_logger(__name__)


class DecompositionAgent(BaseAgent):
    """Break complex queries into subtasks."""
    
    def __init__(self, token_budget: int = 8000, llm_client=None):
        super().__init__("decomposition", token_budget)
        self.llm_client = llm_client
    
    async def execute(self, context: SharedContext) -> SharedContext:
        """Decompose query into subtasks."""
        
        self.logger.info(
            "decomposition_started",
            job_id=context.job_id,
            query=context.user_query[:100]
        )
        
        # Analyze query
        task_types = self._classify_query_types(context.user_query)
        
        # Generate subtasks
        subtasks = self._generate_subtasks(
            context.user_query,
            task_types
        )
        
        # Build dependency graph
        dependencies = self._build_dependency_graph(subtasks)
        
        # Calculate ambiguity
        ambiguity = self._calculate_ambiguity(context.user_query, subtasks)
        
        # Store in context
        context.subtasks.extend(subtasks)
        context.task_graph = dependencies
        context.ambiguity_score = ambiguity
        
        self.logger.info(
            "decomposition_completed",
            job_id=context.job_id,
            subtask_count=len(subtasks),
            ambiguity_score=ambiguity
        )
        
        return context
    
    def _classify_query_types(self, query: str) -> List[TaskType]:
        """Classify query into task types."""
        types = []
        
        query_lower = query.lower()
        
        if any(word in query_lower for word in ["what", "which", "where", "who"]):
            types.append(TaskType.FACTUAL_QA)
        
        if any(word in query_lower for word in ["why", "how", "explain", "compare"]):
            types.append(TaskType.REASONING)
        
        if "?" not in query:
            types.append(TaskType.REASONING)
        
        # Default
        if not types:
            types.append(TaskType.FACTUAL_QA)
        
        return types
    
    def _generate_subtasks(
        self,
        query: str,
        task_types: List[TaskType]
    ) -> List[Subtask]:
        """Generate subtasks from query."""
        
        subtasks = []
        
        # Main information gathering task
        main_task = Subtask(
            id="main",
            description=f"Retrieve information for: {query}",
            task_type=task_types[0] if task_types else TaskType.FACTUAL_QA,
            dependencies=[]
        )
        subtasks.append(main_task)
        
        # If reasoning task, add validation subtask
        if TaskType.REASONING in task_types:
            validation_task = Subtask(
                id="validate",
                description="Validate reasoning and check for gaps",
                task_type=TaskType.REASONING,
                dependencies=["main"]
            )
            subtasks.append(validation_task)
        
        return subtasks
    
    def _build_dependency_graph(
        self,
        subtasks: List[Subtask]
    ) -> Dict[str, Any]:
        """Build execution dependency graph."""
        
        graph = {}
        
        for task in subtasks:
            graph[task.id] = {
                "dependencies": task.dependencies,
                "type": task.task_type.value
            }
        
        return graph
    
    def _calculate_ambiguity(
        self,
        query: str,
        subtasks: List[Subtask]
    ) -> float:
        """Calculate query ambiguity."""
        
        # More subtasks = more ambiguity
        ambiguity = min(0.7, len(subtasks) * 0.2)
        
        # Question mark = more specific
        if "?" in query:
            ambiguity -= 0.1
        
        # Multi-word query might be ambiguous
        if len(query.split()) > 10:
            ambiguity += 0.1
        
        return max(0.0, min(1.0, ambiguity))
