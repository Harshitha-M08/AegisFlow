"""
Shared context schema - central information highway for all agents.

This is the heart of the reliability system. ALL agents communicate through this object only.
NO direct agent-to-agent communication allowed.
"""

from typing import Any, Dict, List, Optional
from datetime import datetime
from pydantic import BaseModel, Field
from enum import Enum


class OrchestrationState(str, Enum):
    """States in the orchestration lifecycle."""
    PENDING = "pending"
    DECOMPOSING = "decomposing"
    RETRIEVING = "retrieving"
    CRITIQUING = "critiquing"
    SYNTHESIZING = "synthesizing"
    COMPRESSING = "compressing"
    COMPLETED = "completed"
    FAILED = "failed"


class TaskType(str, Enum):
    """Classification of task types."""
    FACTUAL_QA = "factual_qa"
    REASONING = "reasoning"
    AMBIGUOUS = "ambiguous"
    ADVERSARIAL = "adversarial"
    CODING = "coding"


class Subtask(BaseModel):
    """A subtask created by decomposition agent."""
    id: str
    description: str
    task_type: TaskType
    dependencies: List[str] = Field(default_factory=list)
    priority: int = 0


class RetrievedChunk(BaseModel):
    """A single retrieved evidence chunk."""
    chunk_id: str
    content: str
    source: str
    relevance_score: float
    retrieval_step: int
    confidence: float = 0.0


class ClaimReview(BaseModel):
    """Critique of a single claim."""
    claim: str
    claim_id: str
    confidence: float
    is_supported: bool
    supporting_chunks: List[str] = Field(default_factory=list)
    issues: List[str] = Field(default_factory=list)
    hallucination_risk: str = "low"
    contradiction_risk: bool = False


class ToolCall(BaseModel):
    """Record of a tool invocation."""
    tool_name: str
    tool_id: str
    input_data: Dict[str, Any]
    output_data: Dict[str, Any]
    status: str  # success, failure, timeout
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    latency_ms: float
    retry_count: int = 0
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ProvenanceLink(BaseModel):
    """Maps output back to source."""
    sentence: str
    source_agent: str
    source_chunk_id: str
    confidence: float
    retrieval_step: int


class Contradiction(BaseModel):
    """Record of detected contradiction."""
    claim_a: str
    claim_b: str
    severity: str  # low, medium, high
    resolution: Optional[str] = None
    resolved: bool = False


class SharedContext(BaseModel):
    """
    CENTRAL CONTEXT OBJECT.
    All agent communication MUST go through this.
    """
    
    # Execution metadata
    job_id: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    
    # User input
    user_query: str
    query_hash: Optional[str] = None
    
    # Orchestration state
    orchestration_state: OrchestrationState = OrchestrationState.PENDING
    state_history: List[tuple[OrchestrationState, datetime]] = Field(default_factory=list)
    
    # Task decomposition
    subtasks: List[Subtask] = Field(default_factory=list)
    task_graph: Dict[str, Any] = Field(default_factory=dict)
    ambiguity_score: float = 0.0
    
    # Retrieved evidence
    retrieved_chunks: List[RetrievedChunk] = Field(default_factory=list)
    total_retrieval_hops: int = 0
    
    # Tool execution
    tool_calls: List[ToolCall] = Field(default_factory=list)
    tool_outputs: Dict[str, Any] = Field(default_factory=dict)
    
    # Critique system
    critique_results: List[ClaimReview] = Field(default_factory=list)
    overall_confidence: float = 0.0
    
    # Contradictions
    contradictions: List[Contradiction] = Field(default_factory=list)
    
    # Provenance
    provenance_map: List[ProvenanceLink] = Field(default_factory=list)
    
    # Synthesis
    final_answer: Optional[str] = None
    synthesis_reasoning: Optional[str] = None
    
    # Token management
    token_usage: Dict[str, int] = Field(default_factory=dict)
    context_budget: int = 32000
    tokens_remaining: int = 32000
    
    # Retries
    retries: Dict[str, int] = Field(default_factory=dict)
    max_retries: int = 2
    
    # Policy & robustness
    policy_violations: List[str] = Field(default_factory=list)
    adversarial_signals: List[Dict[str, Any]] = Field(default_factory=list)
    prompt_injection_detected: bool = False
    
    # Execution trace
    execution_trace: List[Dict[str, Any]] = Field(default_factory=list)
    
    # Metadata
    model_used: str = "gpt-4"
    prompt_version: str = "v1.0"
    
    class Config:
        """Pydantic config."""
        arbitrary_types_allowed = True


class ToolResponse(BaseModel):
    """Standardized tool response contract."""
    status: str  # success, failure, timeout
    error_code: Optional[str] = None
    message: str
    data: Dict[str, Any] = Field(default_factory=dict)
    latency_ms: float
