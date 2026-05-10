"""
Base agent class - foundation for all agent implementations.
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional
from app.schemas.shared_context import SharedContext
from app.logging.structured_logger import get_logger

logger = get_logger(__name__)


class BaseAgent(ABC):
    """Abstract base class for all agents."""
    
    def __init__(self, agent_id: str, token_budget: int = 8000):
        """
        Initialize base agent.
        
        Args:
            agent_id: Unique identifier for this agent
            token_budget: Maximum tokens this agent can consume
        """
        self.agent_id = agent_id
        self.token_budget = token_budget
        self.tokens_used = 0
        self.logger = get_logger(f"agent.{agent_id}")
    
    @abstractmethod
    async def execute(self, context: SharedContext) -> SharedContext:
        """
        Execute agent logic.
        
        Args:
            context: Shared context object
            
        Returns:
            Updated context with agent outputs
        """
        pass
    
    def _log_execution(
        self,
        context: SharedContext,
        decision_reasoning: str,
        confidence: float,
        tokens_consumed: int
    ) -> None:
        """Log agent execution to trace."""
        from app.db.models import Trace
        from app.db.session import SessionLocal
        
        db = SessionLocal()
        try:
            trace = Trace(
                id=f"{context.job_id}-{self.agent_id}-{datetime.utcnow().timestamp()}",
                job_id=context.job_id,
                sequence_number=len(context.execution_trace),
                event_type="agent_invoked",
                agent_id=self.agent_id,
                input_data={},
                output_data={},
                decision_reasoning=decision_reasoning,
                confidence_score=confidence,
                latency_ms=0.0,
                tokens_consumed=tokens_consumed
            )
            db.add(trace)
            db.commit()
        finally:
            db.close()
    
    def _can_allocate_tokens(self, tokens_needed: int) -> bool:
        """Check if agent can allocate more tokens."""
        return (self.tokens_used + tokens_needed) <= self.token_budget
    
    def _allocate_tokens(self, tokens: int) -> bool:
        """Allocate tokens to this agent."""
        if self._can_allocate_tokens(tokens):
            self.tokens_used += tokens
            return True
        return False
