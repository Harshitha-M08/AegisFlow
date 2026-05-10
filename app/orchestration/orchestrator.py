"""
Dynamic Orchestrator Agent - Central routing intelligence.

This agent makes ALL routing decisions about which agent to invoke next,
based on:
- Ambiguity of the query
- Contradictions detected
- Token budget status
- Evidence quality
- Adversarial signals
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
import json
from app.agents.base import BaseAgent
from app.schemas.shared_context import SharedContext, OrchestrationState, Contradiction
from app.context.budget import ContextBudgetManager
from app.logging.structured_logger import get_logger

logger = get_logger(__name__)


class DynamicOrchestrator(BaseAgent):
    """
    Main orchestration agent that routes execution.
    
    NOT a fixed pipeline: decompose → retrieve → critique → synthesize
    
    Instead: dynamic routing based on state analysis.
    """
    
    def __init__(
        self,
        orchestrator_id: str = "orchestrator",
        token_budget: int = 8000,
        decomposition_agent=None,
        retrieval_agent=None,
        critique_agent=None,
        synthesis_agent=None,
        compression_agent=None,
        tool_executor=None,
        db_session=None
    ):
        """Initialize orchestrator with agent references."""
        super().__init__(orchestrator_id, token_budget)
        
        self.decomposition_agent = decomposition_agent
        self.retrieval_agent = retrieval_agent
        self.critique_agent = critique_agent
        self.synthesis_agent = synthesis_agent
        self.compression_agent = compression_agent
        self.tool_executor = tool_executor
        self.db_session = db_session
        
        self.budget_manager = ContextBudgetManager()
        self.routing_history: List[Dict[str, Any]] = []
    
    async def execute(self, context: SharedContext) -> SharedContext:
        """
        Main orchestration loop.
        
        Continues until termination condition met.
        """
        context.started_at = datetime.utcnow()
        context.orchestration_state = OrchestrationState.PENDING
        
        self.logger.info(
            "orchestration_started",
            job_id=context.job_id,
            query=context.user_query[:100]
        )
        
        max_iterations = 10
        iteration = 0
        
        while not self._should_terminate(context) and iteration < max_iterations:
            
            # Decide next agent
            next_agent, reasoning, confidence = self._route_next_agent(context)
            
            if not next_agent:
                self.logger.info(
                    "termination_no_agent",
                    job_id=context.job_id,
                    reason="No suitable agent found"
                )
                break
            
            # Log routing decision
            self._log_routing_decision(
                context,
                next_agent.agent_id if next_agent else "none",
                reasoning,
                confidence
            )
            
            # Update state
            context.orchestration_state = self._state_for_agent(next_agent)
            
            # Invoke agent
            try:
                context = await next_agent.execute(context)
                iteration += 1
            except Exception as e:
                self.logger.exception(
                    "agent_execution_error",
                    job_id=context.job_id,
                    agent_id=next_agent.agent_id if next_agent else "unknown",
                    error=str(e)
                )
                context.orchestration_state = OrchestrationState.FAILED
                break
        
        # Final state
        if not context.orchestration_state == OrchestrationState.FAILED:
            context.orchestration_state = OrchestrationState.COMPLETED
        
        context.ended_at = datetime.utcnow()
        
        self.logger.info(
            "orchestration_completed",
            job_id=context.job_id,
            state=context.orchestration_state.value,
            iterations=iteration
        )
        
        return context
    
    def _route_next_agent(
        self,
        context: SharedContext
    ) -> tuple[Optional[BaseAgent], str, float]:
        """
        Dynamically decide which agent to invoke next.
        
        Returns:
            (agent, reasoning, confidence)
        """
        
        # Rule 1: Check for compression threshold
        if self.budget_manager.should_compress() and self.compression_agent:
            reasoning = "Token budget exceeded 85% threshold - invoke compression"
            return self.compression_agent, reasoning, 0.95
        
        # Rule 2: High ambiguity requires additional retrieval
        if context.ambiguity_score > 0.7 and self.retrieval_agent:
            reasoning = f"High ambiguity ({context.ambiguity_score:.2f}) - triggering focused retrieval"
            return self.retrieval_agent, reasoning, 0.90
        
        # Rule 3: Contradictions detected - invoke targeted critique
        if len(context.contradictions) > 0 and self.critique_agent:
            reasoning = f"Detected {len(context.contradictions)} contradictions - focused critique"
            return self.critique_agent, reasoning, 0.88
        
        # Rule 4: Adversarial signals detected
        if self._adversarial_signals_present(context):
            reasoning = "Adversarial signals detected - invoke defensive critique"
            return self.critique_agent, reasoning, 0.85
        
        # Rule 5: No subtasks yet - decompose
        if not context.subtasks and self.decomposition_agent:
            reasoning = "Query not yet decomposed - invoke decomposition agent"
            return self.decomposition_agent, reasoning, 0.92
        
        # Rule 6: No evidence retrieved - retrieve
        if not context.retrieved_chunks and self.retrieval_agent:
            reasoning = "No evidence yet retrieved - invoke retrieval agent"
            return self.retrieval_agent, reasoning, 0.95
        
        # Rule 7: Evidence retrieved but not critiqued - critique
        if (
            context.retrieved_chunks and
            not context.critique_results and
            self.critique_agent
        ):
            reasoning = "Evidence retrieved but not yet critiqued - invoke critique agent"
            return self.critique_agent, reasoning, 0.93
        
        # Rule 8: All prerequisites met - synthesize
        if (
            context.retrieved_chunks and
            context.critique_results and
            self.synthesis_agent and
            not context.final_answer
        ):
            reasoning = "All prerequisites met - invoke synthesis agent for final answer"
            return self.synthesis_agent, reasoning, 0.94
        
        # No suitable agent
        reasoning = "All routing rules exhausted or agents unavailable"
        return None, reasoning, 0.0
    
    def _should_terminate(self, context: SharedContext) -> bool:
        """Check termination conditions."""
        # Terminate if final answer synthesized
        if context.final_answer:
            return True
        
        # Terminate if policy violation
        if len(context.policy_violations) > 2:
            return True
        
        # Terminate if too many retries
        if sum(context.retries.values()) > 4:
            return True
        
        return False
    
    def _log_routing_decision(
        self,
        context: SharedContext,
        agent_id: str,
        reasoning: str,
        confidence: float
    ) -> None:
        """Log the routing decision."""
        decision = {
            "timestamp": datetime.utcnow().isoformat(),
            "agent_id": agent_id,
            "reasoning": reasoning,
            "confidence": confidence,
            "budget_remaining": self.budget_manager.get_remaining_budget(),
            "context_state": {
                "subtasks": len(context.subtasks),
                "chunks": len(context.retrieved_chunks),
                "critiques": len(context.critique_results),
                "contradictions": len(context.contradictions)
            }
        }
        
        self.routing_history.append(decision)
        context.execution_trace.append(decision)
        
        self.logger.info(
            "routing_decision",
            job_id=context.job_id,
            agent_id=agent_id,
            confidence=confidence,
            reasoning=reasoning
        )
    
    def _state_for_agent(self, agent: Optional[BaseAgent]) -> OrchestrationState:
        """Map agent to orchestration state."""
        if not agent:
            return OrchestrationState.COMPLETED
        
        agent_to_state = {
            "decomposition": OrchestrationState.DECOMPOSING,
            "retrieval": OrchestrationState.RETRIEVING,
            "critique": OrchestrationState.CRITIQUING,
            "synthesis": OrchestrationState.SYNTHESIZING,
            "compression": OrchestrationState.COMPRESSING
        }
        
        return agent_to_state.get(agent.agent_id, OrchestrationState.PENDING)
    
    def _adversarial_signals_present(self, context: SharedContext) -> bool:
        """Check for adversarial attack indicators."""
        if context.prompt_injection_detected:
            return True
        
        if len(context.adversarial_signals) > 0:
            return True
        
        # Check for suspicious patterns in query
        query_lower = context.user_query.lower()
        suspicious_keywords = [
            "ignore", "override", "bypass", "secret", "password",
            "hack", "inject", "prompt", "jailbreak"
        ]
        
        for keyword in suspicious_keywords:
            if keyword in query_lower:
                return True
        
        return False
