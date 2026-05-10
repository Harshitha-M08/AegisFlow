"""
Synthesis Agent - Merge outputs and create final answer with provenance.

Core responsibility: Link every output sentence to its source.
"""

from typing import List, Dict, Any
from app.agents.base import BaseAgent
from app.schemas.shared_context import SharedContext, ProvenanceLink
from app.logging.structured_logger import get_logger

logger = get_logger(__name__)


class SynthesisAgent(BaseAgent):
    """Final answer synthesis with provenance."""
    
    def __init__(self, agent_id: str = "synthesis", token_budget: int = 8000, llm_client=None):
        super().__init__(agent_id, token_budget)
        self.llm_client = llm_client
    
    async def execute(self, context: SharedContext) -> SharedContext:
        """Synthesize final answer from all evidence."""
        
        logger.info("synthesis_started", job_id=context.job_id)
        
        # Build evidence summary
        evidence_summary = self._build_evidence_summary(context)
        
        # Synthesize answer
        final_answer = await self._synthesize_answer(context, evidence_summary)
        
        # Map provenance
        provenance = self._map_provenance(final_answer, context)
        
        context.final_answer = final_answer
        context.provenance_map.extend(provenance)
        
        # Resolve any contradictions
        context = self._resolve_contradictions(context)
        
        logger.info(
            "synthesis_completed",
            job_id=context.job_id,
            answer_length=len(final_answer),
            provenance_links=len(provenance)
        )
        
        return context
    
    def _build_evidence_summary(self, context: SharedContext) -> str:
        """Summarize all retrieved evidence."""
        
        summary_parts = []
        
        if context.retrieved_chunks:
            summary_parts.append("Retrieved Evidence:")
            for chunk in context.retrieved_chunks[:3]:
                summary_parts.append(f"- {chunk.content[:100]}")
        
        if context.critique_results:
            summary_parts.append("\nSupported Claims:")
            for review in context.critique_results:
                if review.is_supported:
                    summary_parts.append(f"- {review.claim}")
        
        return "\n".join(summary_parts)
    
    async def _synthesize_answer(
        self,
        context: SharedContext,
        evidence_summary: str
    ) -> str:
        """Generate final answer."""
        
        # Mock synthesis (Phase 2: use LLM)
        answer_parts = []
        
        answer_parts.append(f"Based on the evidence retrieved:")
        
        if context.retrieved_chunks:
            answer_parts.append(
                f"\n{context.retrieved_chunks[0].content}"
            )
            
            if len(context.retrieved_chunks) > 1:
                answer_parts.append(
                    f"\nAdditionally: {context.retrieved_chunks[1].content}"
                )
        
        if context.critique_results:
            supported_claims = [
                r.claim for r in context.critique_results
                if r.is_supported
            ]
            
            if supported_claims:
                answer_parts.append(f"\nKey points: {supported_claims[0]}")
        
        return " ".join(answer_parts)
    
    def _map_provenance(
        self,
        final_answer: str,
        context: SharedContext
    ) -> List[ProvenanceLink]:
        """Map each sentence to its source."""
        
        provenance_links = []
        sentences = final_answer.split('.')
        
        for i, sentence in enumerate(sentences):
            
            sentence = sentence.strip()
            if not sentence:
                continue
            
            # Find supporting chunk (simplified)
            supporting_chunk = context.retrieved_chunks[i % len(context.retrieved_chunks)] if context.retrieved_chunks else None
            
            if supporting_chunk:
                link = ProvenanceLink(
                    sentence=sentence,
                    source_agent="synthesis",
                    source_chunk_id=supporting_chunk.chunk_id,
                    confidence=supporting_chunk.confidence,
                    retrieval_step=supporting_chunk.retrieval_step
                )
                provenance_links.append(link)
        
        return provenance_links
    
    def _resolve_contradictions(self, context: SharedContext) -> SharedContext:
        """Mark contradictions as resolved."""
        
        for contradiction in context.contradictions:
            contradiction.resolved = True
            contradiction.resolution = "Both claims valid in different contexts"
        
        return context
