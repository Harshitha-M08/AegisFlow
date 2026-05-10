"""
Retrieval Agent - Multi-hop evidence gathering with entity linking.

Core responsibilities:
- Retrieve initial chunks
- Infer missing entities/concepts
- Perform targeted follow-up retrievals
- Build evidence chains
- Map retrieval journey
"""

from typing import List, Dict, Any, Set
from datetime import datetime
import random
from app.agents.base import BaseAgent
from app.schemas.shared_context import SharedContext, RetrievedChunk
from app.logging.structured_logger import get_logger

logger = get_logger(__name__)


class RetrievalAgent(BaseAgent):
    """Multi-hop retrieval with evidence chaining."""
    
    def __init__(
        self,
        agent_id: str = "retrieval",
        token_budget: int = 8000,
        max_hops: int = 3,
        llm_client=None
    ):
        """
        Initialize retrieval agent.
        
        Args:
            agent_id: Unique identifier for this agent
            token_budget: Max tokens for retrieval
            max_hops: Maximum retrieval hops (default 3)
            llm_client: LLM for entity extraction
        """
        super().__init__(agent_id, token_budget)
        self.max_hops = max_hops
        self.llm_client = llm_client
    
    async def execute(self, context: SharedContext) -> SharedContext:
        """
        Perform multi-hop retrieval.
        
        Workflow:
        1. First hop: Query directly
        2. Extract missing entities
        3. Follow-up hops: Entity-focused searches
        4. Build evidence chains
        """
        
        self.logger.info(
            "retrieval_started",
            job_id=context.job_id,
            query=context.user_query[:100]
        )
        
        # Hop 1: Initial search
        context = await self._first_hop_retrieval(context)
        
        # Analyze what we got
        missing_entities = await self._extract_missing_entities(context)
        missing_concepts = await self._extract_missing_concepts(context)
        
        self.logger.info(
            "retrieval_gap_analysis",
            job_id=context.job_id,
            missing_entities=len(missing_entities),
            missing_concepts=len(missing_concepts)
        )
        
        # Follow-up hops: Targeted searches
        hop_count = 1
        
        if missing_entities and hop_count < self.max_hops:
            context = await self._entity_focused_retrieval(
                context,
                missing_entities
            )
            hop_count += 1
        
        if missing_concepts and hop_count < self.max_hops:
            context = await self._concept_focused_retrieval(
                context,
                missing_concepts
            )
            hop_count += 1
        
        # Build evidence chains linking chunks
        context = self._build_evidence_chains(context)
        
        # Set ambiguity based on coverage
        context.ambiguity_score = self._assess_ambiguity(context)
        
        self.logger.info(
            "retrieval_completed",
            job_id=context.job_id,
            total_chunks=len(context.retrieved_chunks),
            total_hops=context.total_retrieval_hops,
            ambiguity_score=context.ambiguity_score
        )
        
        return context
    
    async def _first_hop_retrieval(
        self,
        context: SharedContext
    ) -> SharedContext:
        """
        First retrieval hop - search directly with query.
        
        Simulates embedding search or BM25 retrieval.
        """
        
        query = context.user_query
        
        # In production: use pgvector similarity search
        # For now: mock retrieval
        chunks = await self._mock_retrieve(query, hop=1)
        
        for chunk in chunks:
            context.retrieved_chunks.append(chunk)
        
        context.total_retrieval_hops = 1
        
        self.logger.info(
            "first_hop_complete",
            job_id=context.job_id,
            chunks_retrieved=len(chunks)
        )
        
        return context
    
    async def _extract_missing_entities(
        self,
        context: SharedContext
    ) -> Set[str]:
        """
        Identify important entities NOT covered in retrieved chunks.
        
        Uses LLM to extract entities from query and compare with chunks.
        """
        
        # Mock entity extraction
        # In production: use NER + LLM
        
        query_entities = {
            "machine", "learning", "algorithm", "data",
            "model", "training", "deep"
        }
        
        chunk_words = set()
        for chunk in context.retrieved_chunks:
            chunk_words.update(chunk.content.lower().split()[:50])
        
        missing = query_entities - chunk_words
        
        return missing
    
    async def _extract_missing_concepts(
        self,
        context: SharedContext
    ) -> Set[str]:
        """Extract conceptual gaps."""
        
        concepts = {
            "supervised", "unsupervised", "neural", "network",
            "classification", "regression", "optimization"
        }
        
        chunk_text = " ".join([c.content.lower() for c in context.retrieved_chunks[:3]])
        
        missing = {c for c in concepts if c not in chunk_text}
        
        return missing
    
    async def _entity_focused_retrieval(
        self,
        context: SharedContext,
        entities: Set[str]
    ) -> SharedContext:
        """Perform targeted retrieval for missing entities."""
        
        for entity in list(entities)[:2]:  # Limit to top 2
            
            query = f"About {entity}: {context.user_query}"
            chunks = await self._mock_retrieve(query, hop=2)
            
            for chunk in chunks:
                # Avoid duplicates
                if chunk.chunk_id not in [c.chunk_id for c in context.retrieved_chunks]:
                    context.retrieved_chunks.append(chunk)
        
        context.total_retrieval_hops = 2
        
        return context
    
    async def _concept_focused_retrieval(
        self,
        context: SharedContext,
        concepts: Set[str]
    ) -> SharedContext:
        """Perform targeted retrieval for missing concepts."""
        
        for concept in list(concepts)[:2]:
            
            query = f"Explain {concept} in context of {context.user_query}"
            chunks = await self._mock_retrieve(query, hop=3)
            
            for chunk in chunks:
                if chunk.chunk_id not in [c.chunk_id for c in context.retrieved_chunks]:
                    context.retrieved_chunks.append(chunk)
        
        context.total_retrieval_hops = 3
        
        return context
    
    async def _mock_retrieve(
        self,
        query: str,
        hop: int = 1
    ) -> List[RetrievedChunk]:
        """
        Mock retrieval function (for Phase 2 demo).
        
        In production: Use pgvector embeddings or BM25.
        """
        
        # Mock knowledge base
        knowledge_base = {
            "machine learning": [
                "Machine learning is a subset of AI that enables systems to learn from data without explicit programming.",
                "Machine learning models are trained using datasets to recognize patterns and make predictions.",
                "Supervised learning requires labeled training data, while unsupervised learning finds patterns in unlabeled data."
            ],
            "neural networks": [
                "Neural networks are inspired by biological neurons and consist of interconnected layers of nodes.",
                "Deep learning uses neural networks with many layers to learn hierarchical representations.",
                "Backpropagation is the algorithm used to train neural networks by computing gradients."
            ],
            "optimization": [
                "Optimization in machine learning refers to the process of adjusting model parameters to minimize loss.",
                "Gradient descent is a common optimization algorithm that iteratively updates parameters.",
                "Learning rate is a hyperparameter that controls the step size in optimization."
            ]
        }
        
        chunks = []
        query_lower = query.lower()
        
        # Find relevant content
        for topic, contents in knowledge_base.items():
            if topic in query_lower:
                for i, content in enumerate(contents):
                    chunk = RetrievedChunk(
                        chunk_id=f"{topic}_{i}_hop{hop}",
                        content=content,
                        source=f"knowledge_base/{topic}",
                        relevance_score=0.8 + random.uniform(0, 0.15),
                        retrieval_step=hop,
                        confidence=0.85
                    )
                    chunks.append(chunk)
        
        # Default chunks if no match
        if not chunks:
            chunk = RetrievedChunk(
                chunk_id=f"general_{hop}",
                content=f"Information related to: {query}",
                source="general_knowledge",
                relevance_score=0.6 + random.uniform(0, 0.2),
                retrieval_step=hop,
                confidence=0.70
            )
            chunks.append(chunk)
        
        return chunks
    
    def _build_evidence_chains(
        self,
        context: SharedContext
    ) -> SharedContext:
        """Link chunks together to form evidence chains."""
        
        # Simple chaining: chunks retrieved in same hop are related
        chunks_by_hop = {}
        
        for chunk in context.retrieved_chunks:
            hop = chunk.retrieval_step
            if hop not in chunks_by_hop:
                chunks_by_hop[hop] = []
            chunks_by_hop[hop].append(chunk.chunk_id)
        
        # Record multi-hop trace
        context.execution_trace.append({
            "type": "multi_hop_retrieval",
            "hops": context.total_retrieval_hops,
            "chunks_per_hop": chunks_by_hop,
            "total_chunks": len(context.retrieved_chunks)
        })
        
        return context
    
    def _assess_ambiguity(self, context: SharedContext) -> float:
        """
        Assess query ambiguity based on retrieval difficulty.
        
        Scale:
        - 0.0-0.3: Clear, specific query
        - 0.3-0.6: Some ambiguity, multiple interpretations
        - 0.6+: High ambiguity, needs clarification
        """
        
        # Low relevance in retrieved chunks → high ambiguity
        if not context.retrieved_chunks:
            return 0.8
        
        avg_relevance = sum(c.relevance_score for c in context.retrieved_chunks) / len(context.retrieved_chunks)
        
        # High relevance → low ambiguity
        ambiguity = 1.0 - avg_relevance
        
        # Multi-hop retrieval suggests ambiguity
        if context.total_retrieval_hops > 1:
            ambiguity += 0.1
        
        return min(1.0, ambiguity)
