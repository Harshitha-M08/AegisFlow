# Architecture Decisions

## 1. Shared Context Over Direct Communication

**Decision:** All agents communicate through centralized SharedContext object.

**Rationale:**
- Full auditability - can always reconstruct state
- No hidden dependencies
- Reproducible execution
- Enables crash recovery

**Trade-off:** Slight performance overhead for network calls, but worth cost for reliability.

---

## 2. Explicit vs. Implicit Retry Logic

**Decision:** Retry logic in orchestrator, not in prompts.

**Rationale:**
- Observable retries in execution trace
- Can conditionally retry (don't retry timeouts, do retry hallucinations)
- Prevents retry loops from getting stuck

---

## 3. Token Budget Enforcement

**Decision:** Hard limits, never silent truncation.

**Rationale:**
- Prevents silent quality degradation
- Signals when to invoke compression
- Auditable budget decisions

---

## 4. Critique Agent as Central Reliability Layer

**Decision:** Critique runs after EVERY agent, not just final synthesis.

**Rationale:**
- Catches errors early
- Enables targeted intervention
- Provides per-step confidence scores

---

## 5. PostgreSQL + pgvector

**Decision:** Single database, not separate vector store.

**Rationale:**
- Simpler operational model
- ACID guarantees on all data
- Avoid data sync issues

---

## 6. Structured JSON Logging

**Decision:** All logs as JSON, via structlog.

**Rationale:**
- Machine-parseable
- Enables automated analysis
- Standard in production systems

---

## 7. SSE Streaming vs. WebSocket

**Decision:** Server-Sent Events for one-directional streaming.

**Rationale:**
- Simpler than full bidirectional
- Sufficient for our use case
- Better HTTP compatibility

---

## Future Decisions (Phase 2+)

- [ ] LangGraph vs. custom orchestration
- [ ] Function-calling tools vs. tool_use API
- [ ] Single vs. multiple LLM models
- [ ] Real-time vs. batch evaluation
