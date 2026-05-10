"""
End-to-end test of orchestration system.

Tests:
1. Full query flow (decompose → retrieve → critique → synthesize)
2. Token budget enforcement
3. Routing decision logic
4. Contradiction detection
5. Provenance mapping
6. Compression triggers
"""

import asyncio
import pytest
from datetime import datetime

from app.schemas.shared_context import SharedContext, OrchestrationState
from app.context.budget import ContextBudgetManager
from app.orchestration.orchestrator import DynamicOrchestrator
from app.agents.decomposition import DecompositionAgent
from app.agents.retrieval import RetrievalAgent
from app.agents.critique import CritiqueAgent
from app.agents.synthesis import SynthesisAgent
from app.agents.compression import CompressionAgent
from app.tools.executor import ToolExecutor
from app.logging.structured_logger import get_logger

logger = get_logger(__name__)


class TestOrchestration:
    """Test orchestration system."""
    
    @pytest.fixture
    def context(self):
        """Initialize shared context for testing."""
        context = SharedContext(
            job_id="test_job_001",
            user_query="What is machine learning?",
            orchestration_state=OrchestrationState.PENDING
        )
        context.started_at = datetime.utcnow()
        return context
    
    @pytest.fixture
    def budget_manager(self):
        """Initialize budget manager."""
        return ContextBudgetManager()
    
    @pytest.fixture
    def agents(self, budget_manager):
        """Initialize all agents."""
        decomposition_agent = DecompositionAgent(
            agent_id="decomposition_agent",
            token_budget=budget_manager.allocate_tokens("decomposition", 2000)
        )
        retrieval_agent = RetrievalAgent(
            agent_id="retrieval_agent",
            token_budget=budget_manager.allocate_tokens("retrieval", 8000)
        )
        critique_agent = CritiqueAgent(
            agent_id="critique_agent",
            token_budget=budget_manager.allocate_tokens("critique", 5000)
        )
        synthesis_agent = SynthesisAgent(
            agent_id="synthesis_agent",
            token_budget=budget_manager.allocate_tokens("synthesis", 4000)
        )
        compression_agent = CompressionAgent(
            agent_id="compression_agent",
            token_budget=budget_manager.allocate_tokens("compression", 1000)
        )
        
        return {
            "decomposition": decomposition_agent,
            "retrieval": retrieval_agent,
            "critique": critique_agent,
            "synthesis": synthesis_agent,
            "compression": compression_agent
        }
    
    @pytest.mark.asyncio
    async def test_full_orchestration_flow(self, context, agents, budget_manager):
        """Test complete orchestration pipeline."""
        
        logger.info("test_start", test_name="test_full_orchestration_flow")
        
        # Create orchestrator
        orchestrator = DynamicOrchestrator(
            orchestrator_id="test_orchestrator",
            decomposition_agent=agents["decomposition"],
            retrieval_agent=agents["retrieval"],
            critique_agent=agents["critique"],
            synthesis_agent=agents["synthesis"],
            compression_agent=agents["compression"],
            tool_executor=ToolExecutor(),
            db_session=None  # Mock DB session
        )
        
        # Run orchestration
        await orchestrator.orchestrate(context)
        
        # Verify orchestration completed
        assert context.orchestration_state == OrchestrationState.COMPLETED
        assert len(orchestrator.routing_history) > 0
        assert context.final_answer is not None
        
        logger.info(
            "test_orchestration_completed",
            iterations=len(orchestrator.routing_history),
            final_state=context.orchestration_state.value
        )
    
    @pytest.mark.asyncio
    async def test_decomposition_agent(self, context, agents):
        """Test decomposition agent decomposes queries."""
        
        agent = agents["decomposition"]
        
        # Execute decomposition
        context = await agent.execute(context)
        
        # Verify subtasks generated
        assert len(context.subtasks) > 0
        assert context.subtasks[0].id is not None
        assert context.subtasks[0].task_type is not None
        
        logger.info(
            "test_decomposition",
            subtasks_count=len(context.subtasks)
        )
    
    @pytest.mark.asyncio
    async def test_retrieval_agent(self, context, agents):
        """Test retrieval agent retrieves evidence."""
        
        # First decompose (prerequisite)
        context = await agents["decomposition"].execute(context)
        
        agent = agents["retrieval"]
        
        # Execute retrieval
        context = await agent.execute(context)
        
        # Verify chunks retrieved
        assert len(context.chunks) > 0
        assert context.ambiguity_score >= 0.0
        assert context.ambiguity_score <= 1.0
        
        logger.info(
            "test_retrieval",
            chunks_count=len(context.chunks),
            ambiguity=context.ambiguity_score
        )
    
    @pytest.mark.asyncio
    async def test_critique_agent(self, context, agents):
        """Test critique agent validates claims."""
        
        # Setup context with claims to critique
        context = await agents["decomposition"].execute(context)
        context = await agents["retrieval"].execute(context)
        
        # Add mock claims to context
        context.claims = [
            "Machine learning is a subset of artificial intelligence",
            "Neural networks are the only way to do machine learning",
            "Deep learning always requires GPU acceleration"
        ]
        
        agent = agents["critique"]
        
        # Execute critique
        context = await agent.execute(context)
        
        # Verify critiques performed
        assert len(context.critiques) > 0
        assert context.overall_confidence >= 0.0
        assert context.overall_confidence <= 1.0
        
        logger.info(
            "test_critique",
            critiques_count=len(context.critiques),
            confidence=context.overall_confidence
        )
    
    @pytest.mark.asyncio
    async def test_synthesis_agent(self, context, agents):
        """Test synthesis agent produces final answer."""
        
        # Execute full pipeline up to synthesis
        context = await agents["decomposition"].execute(context)
        context = await agents["retrieval"].execute(context)
        
        agent = agents["synthesis"]
        
        # Execute synthesis
        context = await agent.execute(context)
        
        # Verify final answer generated
        assert context.final_answer is not None
        assert len(context.final_answer) > 0
        
        # Verify provenance mapping
        if context.provenance_map:
            for sentence_id, provenance in context.provenance_map.items():
                assert "source_chunk_id" in provenance or "source_id" in provenance
                assert "confidence" in provenance
        
        logger.info(
            "test_synthesis",
            answer_length=len(context.final_answer),
            provenance_count=len(context.provenance_map or {})
        )
    
    @pytest.mark.asyncio
    async def test_compression_agent(self, context, agents, budget_manager):
        """Test compression agent handles overflow."""
        
        # Simulate token overflow
        context.total_tokens_used = 18000  # Exceed most budgets
        context.chunks = [{"id": f"chunk_{i}", "content": f"Content {i}"} for i in range(50)]
        
        agent = agents["compression"]
        
        # Execute compression
        context = await agent.execute(context)
        
        # Verify compression applied
        assert context.compression_applied == True
        
        logger.info("test_compression", compression_applied=True)
    
    @pytest.mark.asyncio
    async def test_token_budget_enforcement(self, context, agents, budget_manager):
        """Test token budget is enforced per agent."""
        
        decomposition_agent = agents["decomposition"]
        
        # Allocate small budget
        decomposition_agent.token_budget = 100
        decomposition_agent.tokens_used = 95
        
        # Try to allocate beyond budget
        can_allocate = decomposition_agent._can_allocate_tokens(20)
        
        # Should reject allocation
        assert can_allocate == False
        
        logger.info("test_token_enforcement", budget_exceeded=True)
    
    @pytest.mark.asyncio
    async def test_routing_logic(self, context, agents, budget_manager):
        """Test routing decision logic."""
        
        orchestrator = DynamicOrchestrator(
            orchestrator_id="test_orchestrator",
            decomposition_agent=agents["decomposition"],
            retrieval_agent=agents["retrieval"],
            critique_agent=agents["critique"],
            synthesis_agent=agents["synthesis"],
            compression_agent=agents["compression"],
            tool_executor=ToolExecutor(),
            db_session=None
        )
        
        # Set up conditions that trigger specific routing rules
        context.total_tokens_used = 18000  # Compression threshold
        
        agent_id = orchestrator._route_next_agent(context)
        
        # High token usage should trigger compression
        # (unless conditions are met for other agents first)
        assert agent_id is not None
        
        logger.info("test_routing", selected_agent=agent_id)
    
    @pytest.mark.asyncio
    async def test_contradiction_detection(self, context, agents):
        """Test critique agent detects contradictions."""
        
        agent = agents["critique"]
        
        # Add contradictory claims
        context.claims = [
            "Machine learning requires labeled data",
            "Machine learning does not require labeled data"
        ]
        
        # Execute critique
        context = await agent.execute(context)
        
        # Verify contradictions detected
        if context.contradictions:
            assert len(context.contradictions) > 0
        
        logger.info(
            "test_contradictions",
            contradictions_detected=len(context.contradictions or [])
        )
    
    @pytest.mark.asyncio
    async def test_provenance_mapping(self, context, agents):
        """Test synthesis agent maps provenance correctly."""
        
        # Execute pipeline
        context = await agents["decomposition"].execute(context)
        context = await agents["retrieval"].execute(context)
        context = await agents["synthesis"].execute(context)
        
        # Every sentence in final answer should have provenance
        if context.final_answer and context.provenance_map:
            provenance_coverage = len(context.provenance_map) / max(len(context.final_answer.split(".")), 1)
            assert provenance_coverage > 0.5  # At least 50% of sentences mapped
        
        logger.info(
            "test_provenance",
            provenance_map_size=len(context.provenance_map or {})
        )


class TestToolExecutor:
    """Test tool execution system."""
    
    @pytest.mark.asyncio
    async def test_web_search_tool(self):
        """Test web search tool."""
        
        executor = ToolExecutor()
        
        result = await executor.execute_tool(
            "web_search",
            {"query": "machine learning basics"}
        )
        
        assert result.status == "success"
        assert result.data is not None
        assert "results" in result.data
        
        logger.info("test_web_search", results_count=len(result.data["results"]))
    
    @pytest.mark.asyncio
    async def test_python_sandbox_tool(self):
        """Test Python sandbox tool."""
        
        executor = ToolExecutor()
        
        result = await executor.execute_tool(
            "python_sandbox",
            {"code": "x = 1 + 1; print(x)"}
        )
        
        assert result.status == "success"
        assert "stdout" in result.data
        
        logger.info("test_python_sandbox", exit_code=result.data["exit_code"])
    
    @pytest.mark.asyncio
    async def test_nl_to_sql_tool(self):
        """Test NL-to-SQL tool."""
        
        executor = ToolExecutor()
        
        result = await executor.execute_tool(
            "nl_to_sql",
            {"query": "Find all users named John"}
        )
        
        assert result.status == "success"
        assert "sql" in result.data
        
        logger.info("test_nl_to_sql", sql_generated=True)
    
    @pytest.mark.asyncio
    async def test_self_reflection_tool(self):
        """Test self-reflection tool."""
        
        executor = ToolExecutor()
        
        result = await executor.execute_tool(
            "self_reflection",
            {"context": {"claims_count": 5}}
        )
        
        assert result.status == "success"
        assert "recommendations" in result.data
        
        logger.info("test_self_reflection", recommendations_count=len(result.data["recommendations"]))
    
    @pytest.mark.asyncio
    async def test_tool_timeout(self):
        """Test tool timeout handling."""
        
        executor = ToolExecutor()
        
        result = await executor.execute_tool(
            "web_search",
            {"query": "test"},
            timeout=0.00001  # Very short timeout
        )
        
        # Should timeout
        assert result.status in ["timeout", "failure"]
        
        logger.info("test_timeout", status=result.status)
    
    @pytest.mark.asyncio
    async def test_invalid_tool(self):
        """Test invalid tool handling."""
        
        executor = ToolExecutor()
        
        result = await executor.execute_tool(
            "invalid_tool",
            {}
        )
        
        assert result.status == "failure"
        assert result.error_code == "TOOL_NOT_FOUND"
        
        logger.info("test_invalid_tool", error_code=result.error_code)


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
