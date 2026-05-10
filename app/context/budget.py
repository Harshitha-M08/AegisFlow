"""
Context budget management - track token usage per agent.
"""

from dataclasses import dataclass, field
from typing import Dict
import os


@dataclass
class ContextBudgetManager:
    """Manages token budget allocation and enforcement."""
    
    total_budget: int = field(default_factory=lambda: int(os.getenv("MAX_CONTEXT_TOKENS", 32000)))
    per_agent_limit: int = field(default_factory=lambda: int(os.getenv("TOKEN_BUDGET_PER_AGENT", 8000)))
    compression_threshold: float = field(default_factory=lambda: float(os.getenv("COMPRESSION_THRESHOLD", 0.85)))
    
    agent_usage: Dict[str, int] = field(default_factory=dict)
    total_used: int = 0
    
    def allocate_to_agent(self, agent_id: str, tokens: int) -> bool:
        """
        Allocate tokens to an agent.
        Returns True if allocation succeeds, False if budget exceeded.
        """
        if agent_id not in self.agent_usage:
            self.agent_usage[agent_id] = 0
        
        if self.agent_usage[agent_id] + tokens > self.per_agent_limit:
            return False
        
        if self.total_used + tokens > self.total_budget:
            return False
        
        self.agent_usage[agent_id] += tokens
        self.total_used += tokens
        return True
    
    def get_remaining_budget(self) -> int:
        """Get remaining token budget."""
        return self.total_budget - self.total_used
    
    def get_agent_remaining(self, agent_id: str) -> int:
        """Get remaining budget for specific agent."""
        used = self.agent_usage.get(agent_id, 0)
        return self.per_agent_limit - used
    
    def should_compress(self) -> bool:
        """Check if compression should be triggered."""
        usage_ratio = self.total_used / self.total_budget
        return usage_ratio >= self.compression_threshold
    
    def reset(self) -> None:
        """Reset budget tracking."""
        self.agent_usage.clear()
        self.total_used = 0
