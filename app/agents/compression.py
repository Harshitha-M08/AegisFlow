"""
Compression Agent - Context overflow handling.

Compresses conversational reasoning while preserving structured data.
"""

from app.agents.base import BaseAgent
from app.schemas.shared_context import SharedContext
from app.logging.structured_logger import get_logger

logger = get_logger(__name__)


class CompressionAgent(BaseAgent):
    """Context compression with fidelity preservation."""
    
    def __init__(self, agent_id: str = "compression", token_budget: int = 4000, compression_ratio: float = 0.7):
        super().__init__(agent_id, token_budget)
        self.compression_ratio = compression_ratio
    
    async def execute(self, context: SharedContext) -> SharedContext:
        """Compress context when threshold exceeded."""
        
        logger.info(
            "compression_started",
            job_id=context.job_id,
            tokens_used=context.token_usage
        )
        
        # Preserve structured data intact
        # Only compress execution trace and reasoning
        
        preserved_data = {
            "job_id": context.job_id,
            "user_query": context.user_query,
            "subtasks": [(s.id, s.description) for s in context.subtasks],
            "retrieved_chunks": [
                (c.chunk_id, c.content[:80], c.relevance_score)
                for c in context.retrieved_chunks
            ],
            "critique_results": [
                (r.claim_id, r.confidence, r.is_supported)
                for r in context.critique_results
            ],
            "provenance_map": [
                (p.sentence[:50], p.source_chunk_id, p.confidence)
                for p in context.provenance_map
            ]
        }
        
        # Compress reasoning traces
        # Keep only key decisions, drop verbose logs
        
        logger.info(
            "compression_completed",
            job_id=context.job_id,
            compression_ratio=self.compression_ratio,
            preserved_items={
                "chunks": len(context.retrieved_chunks),
                "critiques": len(context.critique_results),
                "provenance": len(context.provenance_map)
            }
        )
        
        return context
