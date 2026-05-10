"""
Database models for the reliability system.
"""

from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, Text, JSON, Boolean, ForeignKey, Index
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()


class Job(Base):
    """Execution job record."""
    __tablename__ = "jobs"

    id = Column(String(36), primary_key=True)
    user_query = Column(Text, nullable=False)
    query_hash = Column(String(64), nullable=True, index=True)
    status = Column(String(20), default="pending", index=True)
    
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    started_at = Column(DateTime, nullable=True)
    ended_at = Column(DateTime, nullable=True)
    
    model_used = Column(String(50), default="gpt-4")
    prompt_version = Column(String(20), default="v1.0")
    
    final_answer = Column(Text, nullable=True)
    overall_confidence = Column(Float, default=0.0)
    
    total_tokens_used = Column(Integer, default=0)
    total_retries = Column(Integer, default=0)
    
    policy_violations = Column(JSON, default=[])
    adversarial_signals_count = Column(Integer, default=0)
    
    traces = relationship("Trace", back_populates="job", cascade="all, delete-orphan")
    eval_runs = relationship("EvalRun", back_populates="job")


class Trace(Base):
    """Execution trace - detailed log of orchestration decisions."""
    __tablename__ = "traces"

    id = Column(String(36), primary_key=True)
    job_id = Column(String(36), ForeignKey("jobs.id"), nullable=False, index=True)
    
    sequence_number = Column(Integer, nullable=False)
    event_type = Column(String(50), nullable=False)  # agent_invoked, tool_called, critique_reviewed, etc.
    agent_id = Column(String(50), nullable=True, index=True)
    
    input_data = Column(JSON, nullable=True)
    output_data = Column(JSON, nullable=True)
    
    decision_reasoning = Column(Text, nullable=True)
    confidence_score = Column(Float, nullable=True)
    
    latency_ms = Column(Float, nullable=False)
    tokens_consumed = Column(Integer, default=0)
    
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    
    tool_calls = relationship("ToolCall", back_populates="trace")
    job = relationship("Job", back_populates="traces")


class ToolCall(Base):
    """Tool invocation record."""
    __tablename__ = "tool_calls"

    id = Column(String(36), primary_key=True)
    trace_id = Column(String(36), ForeignKey("traces.id"), nullable=False, index=True)
    
    tool_name = Column(String(100), nullable=False, index=True)
    input_data = Column(JSON, nullable=False)
    output_data = Column(JSON, nullable=True)
    
    status = Column(String(20), nullable=False)  # success, failure, timeout
    error_code = Column(String(100), nullable=True)
    error_message = Column(Text, nullable=True)
    
    latency_ms = Column(Float, nullable=False)
    retry_count = Column(Integer, default=0)
    
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    
    trace = relationship("Trace", back_populates="tool_calls")


class EvalRun(Base):
    """Evaluation run record."""
    __tablename__ = "eval_runs"

    id = Column(String(36), primary_key=True)
    job_id = Column(String(36), ForeignKey("jobs.id"), nullable=True)
    
    eval_case_id = Column(String(100), nullable=False, index=True)
    eval_category = Column(String(50), nullable=False)  # baseline, ambiguous, adversarial
    query = Column(Text, nullable=False)
    
    system_output = Column(Text, nullable=False)
    
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    
    scores = relationship("EvalScore", back_populates="eval_run", cascade="all, delete-orphan")
    job = relationship("Job", back_populates="eval_runs")


class EvalScore(Base):
    """Evaluation score for a dimension."""
    __tablename__ = "eval_scores"

    id = Column(String(36), primary_key=True)
    eval_run_id = Column(String(36), ForeignKey("eval_runs.id"), nullable=False, index=True)
    
    dimension = Column(String(100), nullable=False)  # correctness, citation_accuracy, etc.
    numeric_score = Column(Float, nullable=False)
    explanation = Column(Text, nullable=False)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    eval_run = relationship("EvalRun", back_populates="scores")


class PromptVersion(Base):
    """Prompt version history."""
    __tablename__ = "prompt_versions"

    id = Column(String(36), primary_key=True)
    version_number = Column(String(20), nullable=False, unique=True, index=True)
    
    agent_id = Column(String(50), nullable=False, index=True)
    content = Column(Text, nullable=False)
    
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    approver_note = Column(Text, nullable=True)
    
    reviews = relationship("PromptReview", back_populates="prompt_version")


class PromptReview(Base):
    """Prompt review and approval history."""
    __tablename__ = "prompt_reviews"

    id = Column(String(36), primary_key=True)
    prompt_version_id = Column(String(36), ForeignKey("prompt_versions.id"), nullable=False)
    
    old_version = Column(String(20), nullable=True)
    decision = Column(String(20), nullable=False)  # approved, rejected
    reasoning = Column(Text, nullable=False)
    
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    
    prompt_version = relationship("PromptVersion", back_populates="reviews")


class ProvenanceMap(Base):
    """Sentence-level provenance mapping."""
    __tablename__ = "provenance_maps"

    id = Column(String(36), primary_key=True)
    job_id = Column(String(36), ForeignKey("jobs.id"), nullable=False, index=True)
    
    sentence = Column(Text, nullable=False)
    source_agent = Column(String(50), nullable=False)
    source_chunk_id = Column(String(100), nullable=True)
    confidence = Column(Float, nullable=False)
    
    created_at = Column(DateTime, default=datetime.utcnow)


class PolicyViolation(Base):
    """Policy violation records."""
    __tablename__ = "policy_violations"

    id = Column(String(36), primary_key=True)
    job_id = Column(String(36), ForeignKey("jobs.id"), nullable=False, index=True)
    
    violation_type = Column(String(100), nullable=False)
    description = Column(Text, nullable=False)
    severity = Column(String(20), nullable=False)  # low, medium, high
    
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)


class ContradictionRecord(Base):
    """Recorded contradictions during synthesis."""
    __tablename__ = "contradiction_records"

    id = Column(String(36), primary_key=True)
    job_id = Column(String(36), ForeignKey("jobs.id"), nullable=False, index=True)
    
    claim_a = Column(Text, nullable=False)
    claim_b = Column(Text, nullable=False)
    
    severity = Column(String(20), nullable=False)
    resolution = Column(Text, nullable=True)
    resolved = Column(Boolean, default=False)
    
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)


# Create indexes for performance
Index('ix_jobs_created_at', Job.created_at)
Index('ix_traces_job_id_sequence', Trace.job_id, Trace.sequence_number)
Index('ix_tool_calls_tool_name', ToolCall.tool_name)
Index('ix_eval_runs_category', EvalRun.eval_category)
