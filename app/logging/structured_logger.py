"""
Structured logging configuration using structlog.
"""

import json
import logging
import structlog
from datetime import datetime
from pythonjsonlogger import jsonlogger
from pathlib import Path
from typing import Any


def setup_structlog(log_level: str = "INFO", json_format: bool = True) -> None:
    """Initialize structlog with JSON formatting."""
    
    # Create logs directory if it doesn't exist
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    # Configure structlog
    timestamper = structlog.processors.TimeStamper(fmt="iso", utc=True)
    
    shared_processors = [
        timestamper,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
    ]
    
    structlog.configure(
        processors=shared_processors,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )
    
    # Configure standard library logging
    handler = logging.StreamHandler()
    if json_format:
        formatter = jsonlogger.JsonFormatter(
            '%(timestamp)s %(level)s %(name)s %(message)s',
            timestamp=True
        )
    else:
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
    
    handler.setFormatter(formatter)
    
    root_logger = logging.getLogger()
    root_logger.addHandler(handler)
    root_logger.setLevel(log_level)


def get_logger(name: str) -> structlog.typing.FilteringBoundLogger:
    """Get a structlog logger."""
    return structlog.get_logger(name)


class ExecutionLogger:
    """Helper for structured execution logging."""
    
    def __init__(self, job_id: str, logger: structlog.typing.FilteringBoundLogger):
        self.job_id = job_id
        self.logger = logger
    
    def log_agent_invocation(
        self,
        agent_id: str,
        input_data: dict,
        confidence: float = 0.0,
        reasoning: str = ""
    ) -> None:
        """Log agent invocation."""
        self.logger.info(
            "agent_invoked",
            job_id=self.job_id,
            agent_id=agent_id,
            input_hash=hash(str(input_data)),
            confidence=confidence,
            reasoning=reasoning
        )
    
    def log_tool_call(
        self,
        tool_name: str,
        latency_ms: float,
        status: str,
        retry_count: int = 0
    ) -> None:
        """Log tool invocation."""
        self.logger.info(
            "tool_called",
            job_id=self.job_id,
            tool_name=tool_name,
            latency_ms=latency_ms,
            status=status,
            retry_count=retry_count
        )
    
    def log_critique_decision(
        self,
        claims_reviewed: int,
        hallucination_count: int,
        contradiction_count: int
    ) -> None:
        """Log critique decisions."""
        self.logger.info(
            "critique_completed",
            job_id=self.job_id,
            claims_reviewed=claims_reviewed,
            hallucination_count=hallucination_count,
            contradiction_count=contradiction_count
        )
    
    def log_policy_violation(
        self,
        violation_type: str,
        description: str,
        severity: str
    ) -> None:
        """Log policy violation."""
        self.logger.warning(
            "policy_violation",
            job_id=self.job_id,
            violation_type=violation_type,
            description=description,
            severity=severity
        )
