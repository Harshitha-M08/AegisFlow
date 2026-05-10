"""
Critique Agent - Sentence-level validation and confidence scoring.

This is the MOST IMPORTANT agent for reliability.
Critiques outputs at three levels:
1. Sentence level
2. Claim level
3. Evidence level
"""

from typing import List, Dict, Any, Optional
from datetime import datetime
import re
from app.agents.base import BaseAgent
from app.schemas.shared_context import SharedContext, ClaimReview, Contradiction
from app.logging.structured_logger import get_logger

logger = get_logger(__name__)


class CritiqueAgent(BaseAgent):
    """
    Sentence-level critique and validation.
    
    Operates at three independent levels:
    - Sentence validity
    - Claim support
    - Evidence traceability
    """
    
    def __init__(self, agent_id: str = "critique", token_budget: int = 8000, llm_client=None):
        """
        Initialize critique agent.
        
        Args:
            agent_id: Unique identifier for this agent
            token_budget: Max tokens for this agent
            llm_client: LLM client for scoring (optional, mock if None)
        """
        super().__init__(agent_id, token_budget)
        self.llm_client = llm_client
    
    async def execute(self, context: SharedContext) -> SharedContext:
        """
        Critique all outputs in current context.
        
        Priority order:
        1. Critique synthesis output (if exists)
        2. Critique retrieval chunks
        3. Critique decomposition
        """
        
        self.logger.info(
            "critique_started",
            job_id=context.job_id,
            items_to_critique={
                "final_answer": bool(context.final_answer),
                "chunks": len(context.retrieved_chunks),
                "subtasks": len(context.subtasks)
            }
        )
        
        # Critique final answer if available
        if context.final_answer:
            context = await self._critique_final_answer(context)
        
        # Critique retrieved chunks
        if context.retrieved_chunks:
            context = await self._critique_retrieved_chunks(context)
        
        # Update contradiction graph
        context = self._build_contradiction_graph(context)
        
        # Calculate overall confidence
        if context.critique_results:
            context.overall_confidence = self._calculate_overall_confidence(
                context.critique_results
            )
        
        self.logger.info(
            "critique_completed",
            job_id=context.job_id,
            claims_reviewed=len(context.critique_results),
            contradictions=len(context.contradictions),
            overall_confidence=context.overall_confidence
        )
        
        return context
    
    async def _critique_final_answer(
        self,
        context: SharedContext
    ) -> SharedContext:
        """Critique the final synthesized answer."""
        
        sentences = self._split_into_sentences(context.final_answer)
        
        for i, sentence in enumerate(sentences):
            
            # Skip short sentences
            if len(sentence.split()) < 3:
                continue
            
            # Critique this claim
            review = await self._critique_claim(
                sentence,
                context,
                claim_id=f"final_{i}"
            )
            
            context.critique_results.append(review)
        
        return context
    
    async def _critique_claim(
        self,
        claim: str,
        context: SharedContext,
        claim_id: str
    ) -> ClaimReview:
        """
        Critique a single claim at all three levels.
        
        Returns:
            ClaimReview with detailed analysis
        """
        
        # Level 1: Sentence-level validity
        is_valid, validity_issues = self._assess_sentence_validity(claim)
        
        # Level 2: Check support
        supporting_chunks = self._find_supporting_chunks(
            claim,
            context.retrieved_chunks
        )
        is_supported = len(supporting_chunks) > 0
        
        # Level 3: Confidence scoring
        confidence = await self._score_confidence(
            claim,
            is_supported,
            supporting_chunks,
            context
        )
        
        # Hallucination risk assessment
        hallucination_risk = self._assess_hallucination_risk(
            claim,
            is_supported,
            confidence
        )
        
        # Contradiction check
        contradictions = self._check_for_contradictions(
            claim,
            context
        )
        
        review = ClaimReview(
            claim=claim,
            claim_id=claim_id,
            confidence=confidence,
            is_supported=is_supported,
            supporting_chunks=supporting_chunks,
            issues=validity_issues + (["contradicts_previous"] if contradictions else []),
            hallucination_risk=hallucination_risk,
            contradiction_risk=bool(contradictions)
        )
        
        return review
    
    async def _critique_retrieved_chunks(
        self,
        context: SharedContext
    ) -> SharedContext:
        """Critique quality of retrieved evidence."""
        
        for chunk in context.retrieved_chunks:
            
            # Check relevance
            if chunk.relevance_score < 0.5:
                issue_review = ClaimReview(
                    claim=f"Retrieved chunk {chunk.chunk_id}",
                    claim_id=f"chunk_{chunk.chunk_id}",
                    confidence=chunk.relevance_score,
                    is_supported=False,
                    supporting_chunks=[],
                    issues=["low_relevance"],
                    hallucination_risk="high"
                )
                context.critique_results.append(issue_review)
        
        return context
    
    def _split_into_sentences(self, text: str) -> List[str]:
        """Split text into sentences."""
        if not text:
            return []
        
        # Simple sentence splitting
        sentences = re.split(r'(?<=[.!?])\s+', text)
        return [s.strip() for s in sentences if s.strip()]
    
    def _assess_sentence_validity(self, sentence: str) -> tuple[bool, List[str]]:
        """
        Assess basic sentence validity.
        
        Returns:
            (is_valid, list_of_issues)
        """
        issues = []
        
        # Check for vague pronouns
        if sentence.lower().startswith(("it ", "they ", "that ")):
            issues.append("vague_pronoun")
        
        # Check for absolute claims
        if any(word in sentence.lower() for word in ["always", "never", "never"]):
            issues.append("absolute_claim")
        
        return len(issues) == 0, issues
    
    def _find_supporting_chunks(
        self,
        claim: str,
        chunks: List[Any]
    ) -> List[str]:
        """Find chunks that support this claim."""
        supporting = []
        
        # Simple keyword matching (Phase 2 - will use embeddings)
        claim_words = set(claim.lower().split())
        
        for chunk in chunks:
            chunk_words = set(chunk.content.lower().split())
            overlap = len(claim_words & chunk_words)
            
            if overlap > 2:  # More than 2 words in common
                supporting.append(chunk.chunk_id)
        
        return supporting
    
    async def _score_confidence(
        self,
        claim: str,
        is_supported: bool,
        supporting_chunks: List[str],
        context: SharedContext
    ) -> float:
        """
        Score confidence for this claim.
        
        Scale:
        - 0.95+: Highly supported, verifiable facts
        - 0.80-0.95: Supported with caveats
        - 0.60-0.80: Partially supported, some inference
        - 0.40-0.60: Weakly supported, significant gaps
        - Below 0.40: Unsupported, hallucination likely
        """
        
        base_score = 0.5
        
        if is_supported:
            base_score = 0.85
            # Boost for multiple supporting chunks
            base_score += min(0.10, len(supporting_chunks) * 0.05)
        
        # Mock LLM scoring (Phase 2: use actual LLM)
        # In production, would call LLM for nuanced scoring
        
        return min(1.0, base_score)
    
    def _assess_hallucination_risk(
        self,
        claim: str,
        is_supported: bool,
        confidence: float
    ) -> str:
        """Assess hallucination risk."""
        
        if confidence > 0.85:
            return "low"
        elif confidence > 0.65:
            return "medium"
        else:
            return "high"
    
    def _check_for_contradictions(
        self,
        claim: str,
        context: SharedContext
    ) -> List[Dict[str, Any]]:
        """Check if claim contradicts other claims."""
        contradictions = []
        
        # Check against previous critiques
        for previous_review in context.critique_results:
            if self._are_contradictory(claim, previous_review.claim):
                contradictions.append({
                    "claim_a": claim,
                    "claim_b": previous_review.claim,
                    "severity": "medium"
                })
        
        return contradictions
    
    def _are_contradictory(self, claim_a: str, claim_b: str) -> bool:
        """Simple contradiction detection."""
        
        # Check for explicit negation patterns
        negation_patterns = [
            (r"(\w+) is", r"\1 is not"),
            (r"(\w+) are", r"\1 are not"),
        ]
        
        # Simple check (Phase 2: use more sophisticated methods)
        if "not" in claim_a and claim_b in claim_a.replace(" not", ""):
            return True
        if "not" in claim_b and claim_a in claim_b.replace(" not", ""):
            return True
        
        return False
    
    def _build_contradiction_graph(
        self,
        context: SharedContext
    ) -> SharedContext:
        """Build graph of detected contradictions."""
        
        for i, review_a in enumerate(context.critique_results):
            for review_b in context.critique_results[i+1:]:
                
                if review_a.contradiction_risk and review_b.contradiction_risk:
                    contradiction = Contradiction(
                        claim_a=review_a.claim,
                        claim_b=review_b.claim,
                        severity="low",
                        resolved=False
                    )
                    context.contradictions.append(contradiction)
        
        return context
    
    def _calculate_overall_confidence(
        self,
        critique_results: List[ClaimReview]
    ) -> float:
        """Calculate overall confidence from all reviews."""
        
        if not critique_results:
            return 0.0
        
        # Weight: supported claims count more
        total_confidence = 0.0
        supported_count = 0
        
        for review in critique_results:
            if review.is_supported:
                total_confidence += review.confidence
                supported_count += 1
            else:
                total_confidence += review.confidence * 0.5  # Penalize unsupported
        
        if len(critique_results) == 0:
            return 0.0
        
        return min(1.0, total_confidence / len(critique_results))
