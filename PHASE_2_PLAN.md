# Phase 2 Implementation Plan

## Objective

Build the actual AI orchestration intelligence.

**Time Estimate:** 12-15 hours  
**Key Focus:** Reliability through critique and dynamic routing

---

## 1. Dynamic Orchestrator Agent (FIRST)

### Location
`app/orchestration/orchestrator.py`

### Logic

```python
class DynamicOrchestrator:
    
    async def orchestrate(self, context: SharedContext) -> SharedContext:
        """Main orchestration loop."""
        
        while not context.is_complete():
            
            # Analyze current state
            next_agent = self._route_next_agent(context)
            confidence = self._assess_routing_confidence(context)
            reasoning = self._explain_routing_decision(context)
            
            # Log the decision
            logger.info("routing_decision", routing=next_agent, confidence=confidence)
            
            # Invoke agent
            context = await next_agent.execute(context)
            
            # Handle failures
            if not context.succeeded():
                if context.retries_remaining() > 0:
                    context = await self._retry_with_modification(context, next_agent)
        
        return context

    def _route_next_agent(self, context: SharedContext) -> Agent:
        """Dynamic routing based on current state."""
        
        if context.ambiguity_score > 0.7:
            return self.retrieval_agent  # More hops
        
        elif self._contradictions_detected(context):
            return self.critique_agent  # Targeted critique
        
        elif context.token_usage > self.budget_manager.get_threshold():
            return self.compression_agent
        
        elif not context.subtasks:
            return self.decomposition_agent
        
        elif not context.retrieved_chunks:
            return self.retrieval_agent
        
        else:
            return self.synthesis_agent
```

### Tests
- Routing logic with different ambiguity scores
- Token budget decision points
- Contradiction detection triggers
- Retry handling

---

## 2. Critique Agent (MOST IMPORTANT)

### Location
`app/agents/critique.py`

### Core Capability: Sentence-Level Validation

```python
class CritiqueAgent:
    
    async def critique(self, context: SharedContext) -> SharedContext:
        """Critique ALL outputs at sentence level."""
        
        output_to_critique = context.get_latest_output()
        sentences = self._split_into_sentences(output_to_critique)
        
        reviews = []
        for i, sentence in enumerate(sentences):
            
            # For each claim, assess
            review = {
                "claim": sentence,
                "confidence": await self._rate_confidence(sentence, context),
                "supported": await self._is_supported(sentence, context),
                "supporting_chunks": await self._find_supporting_chunks(sentence),
                "hallucination_risk": await self._assess_hallucination_risk(sentence),
                "contradictions": await self._find_contradictions(sentence, context)
            }
            reviews.append(review)
        
        context.critique_results.extend(reviews)
        return context
    
    async def _rate_confidence(self, claim: str, context: SharedContext) -> float:
        """
        Use LLM to rate confidence for this specific claim.
        
        Scoring:
        - 0.95+: Well-supported, verifiable facts
        - 0.80-0.95: Supported but with caveats
        - 0.60-0.80: Partially supported, some reasoning
        - 0.40-0.60: Weakly supported, needs more evidence
        - Below 0.40: Unsupported, hallucination risk
        """
        
        prompt = f"""
        Rate confidence (0-1) for this claim given evidence:
        
        Claim: {claim}
        
        Evidence: {context.retrieved_chunks}
        
        Return JSON: {{"confidence": 0.85, "reasoning": "..."}}
        """
        
        response = await self.llm.call(prompt)
        return response["confidence"]
    
    async def _is_supported(self, claim: str, context: SharedContext) -> bool:
        """Check if claim is directly supported by retrieved chunks."""
        pass
    
    async def _assess_hallucination_risk(self, claim: str) -> str:
        """Return: "low", "medium", "high"."""
        pass
```

### Scoring Framework

For each claim:
- **Correctness** (0-1): Is claim accurate?
- **Support** (0-1): Is it backed by citations?
- **Clarity** (0-1): Is meaning unambiguous?
- **Hallucination Risk** (low/med/high): Fabrication likelihood?

---

## 3. Retrieval Agent (Multi-Hop)

### Location
`app/agents/retrieval.py`

### Multi-Hop Logic

```python
class RetrievalAgent:
    
    async def retrieve(self, context: SharedContext) -> SharedContext:
        """Multi-hop retrieval with entity linking."""
        
        # First hop: Initial query
        chunks_1 = await self._search_embeddings(context.user_query)
        context.retrieved_chunks.extend(chunks_1)
        
        # Analyze what's missing
        missing_entities = await self._infer_missing_entities(chunks_1)
        missing_concepts = await self._infer_missing_concepts(chunks_1)
        
        # Second hop: Targeted searches
        for entity in missing_entities:
            chunks_2 = await self._search_embeddings(f"About {entity}")
            context.retrieved_chunks.extend(chunks_2)
        
        # Link chunks together
        context = self._build_evidence_chains(context)
        
        return context
    
    def _build_evidence_chains(self, context: SharedContext) -> SharedContext:
        """Create multi-hop_trace showing retrieval journey."""
        pass
```

### Metrics to Track
- Retrieval hops (1, 2, 3, ...)
- Chunk relevance scores
- Entity linking success
- Evidence chain completeness

---

## 4. Tool System

### Location
`app/tools/`

### 4 Tools to Implement

#### 1. Web Search Tool
```python
async def web_search(query: str) -> ToolResponse:
    """Simulated or real web search."""
    return ToolResponse(
        status="success",
        data={
            "results": [
                {"url": "...", "title": "...", "snippet": "..."}
            ]
        }
    )
```

#### 2. Python Sandbox Tool
```python
async def execute_python(code: str) -> ToolResponse:
    """Execute code in isolated environment."""
    # Use: restricted_python or similar
    return ToolResponse(
        status="success",
        data={"stdout": "...", "stderr": "", "exit_code": 0}
    )
```

#### 3. NL-to-SQL Tool
```python
async def nl_to_sql(query: str) -> ToolResponse:
    """Convert natural language to SQL."""
    # Use LLM to generate SQL
    # Validate against dangerous patterns
    return ToolResponse(
        status="success",
        data={"sql": "...", "results": [...]}
    )
```

#### 4. Self-Reflection Tool
```python
async def self_reflect(context: SharedContext) -> ToolResponse:
    """Analyze previous outputs for contradictions."""
    pass
```

### Tool Contract

**EVERY tool returns:**
```python
{
  "status": "success|failure|timeout",
  "error_code": "...",
  "message": "...",
  "data": {...},
  "latency_ms": 1234
}
```

---

## 5. Decomposition Agent

### Location
`app/agents/decomposition.py`

```python
class DecompositionAgent:
    
    async def decompose(self, context: SharedContext) -> SharedContext:
        """Break query into typed subtasks."""
        
        prompt = f"""
        Break this query into subtasks:
        Query: {context.user_query}
        
        Return:
        {{
          "subtasks": [
            {{"id": "sub1", "description": "...", "type": "factual_qa"}}
          ],
          "dependencies": [...],
          "ambiguity_score": 0.5
        }}
        """
        
        response = await self.llm.call(prompt)
        
        # Store in context
        for subtask in response["subtasks"]:
            context.subtasks.append(Subtask(**subtask))
        
        return context
```

---

## 6. Synthesis Agent

### Location
`app/agents/synthesis.py`

```python
class SynthesisAgent:
    
    async def synthesize(self, context: SharedContext) -> SharedContext:
        """Merge outputs with provenance."""
        
        # Combine all evidence
        prompt = f"""
        Synthesize final answer from:
        
        Retrieved chunks: {context.retrieved_chunks}
        Critique results: {context.critique_results}
        
        Return: clear, cite every claim
        """
        
        final_answer = await self.llm.call(prompt)
        
        # Link sentences to sources
        provenance = await self._map_provenance(final_answer, context)
        context.provenance_map.extend(provenance)
        context.final_answer = final_answer
        
        return context
```

---

## 7. Integration & Testing

### Phase 2 Test Coverage

```python
# tests/test_agents.py

def test_orchestrator_routing_on_ambiguity():
    """High ambiguity triggers retrieval."""
    pass

def test_critique_hallucination_detection():
    """Critique catches unsupported claims."""
    pass

def test_multi_hop_retrieval():
    """Retrieval performs 2+ hops."""
    pass

def test_tool_failure_handling():
    """Tool timeout triggers retry."""
    pass

def test_provenance_mapping():
    """Final sentences link to sources."""
    pass

def test_contradiction_resolution():
    """Conflicting claims identified and resolved."""
    pass
```

---

## Git Commits (Phase 2)

```
feat: implement dynamic orchestrator with routing logic
feat: add critique agent with sentence-level validation
feat: implement multi-hop retrieval with entity linking
feat: add 4-tool system (web search, sandbox, NL-SQL, reflection)
feat: implement decomposition and synthesis agents
test: add comprehensive agent integration tests
docs: update architecture with agent details
```

---

## Success Criteria

- ✅ Orchestrator makes 3+ routing decisions
- ✅ Critique returns sentence-level reviews
- ✅ Retrieval performs multi-hop searches
- ✅ All tools return proper error contracts
- ✅ Provenance maps every output sentence
- ✅ Contradictions detected and resolved
- ✅ Token budget enforced end-to-end

---

## Stay Tuned for Phase 2

These agents will transform the system from infrastructure to intelligence.

**The orchestration engine is the heart of the reliability system.**
