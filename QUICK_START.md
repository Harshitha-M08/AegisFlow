# Quick Start Guide

## 30-Second Setup

### 1. Copy Environment

```bash
cp .env.example .env
```

### 2. Edit .env

Add your OpenAI API key:

```env
OPENAI_API_KEY=sk-your-key-here
```

### 3. Start Services

```bash
docker-compose up --build
```

Wait for:
```
✓ postgres_1 | database system is ready to accept connections
✓ redis_1 | Ready to accept connections
✓ api_1 | Uvicorn running on http://0.0.0.0:8000
✓ celery_1 | celery worker ready
```

### 4. Test API

```bash
# Health check
curl http://localhost:8000/health

# Try a query (with SSE streaming)
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"query": "What is machine learning?"}'

# Get trace of job
curl http://localhost:8000/trace/job-123

# Get latest evals
curl http://localhost:8000/evals/latest
```

---

## Development Commands

### Run Locally (without Docker)

```bash
# Setup
make setup

# Start API
make run

# In another terminal, start Redis
redis-server

# In another, start Celery
make celery

# Run tests
make test
```

### Lint Code

```bash
make lint
```

### View Logs

```bash
docker-compose logs -f api
```

### Database Operations

```bash
# Create migration
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head

# Rollback
alembic downgrade -1
```

---

## Database Access

### PostgreSQL Connection

```bash
# From host
psql postgresql://aigov_user:aigov_password@localhost:5432/aigov_db

# From Docker
docker exec -it aigov_postgres psql -U aigov_user aigov_db
```

### Common Queries

```sql
-- List all jobs
SELECT id, user_query, status, created_at FROM jobs ORDER BY created_at DESC;

-- Get traces for a job
SELECT sequence_number, event_type, agent_id, latency_ms FROM traces 
WHERE job_id = 'job-123' ORDER BY sequence_number;

-- View tool calls
SELECT tool_name, status, latency_ms, retry_count FROM tool_calls 
WHERE trace_id IN (...);
```

---

## Troubleshooting

### PostgreSQL won't start

```bash
# Check logs
docker-compose logs postgres

# Reset database
docker-compose down -v
docker-compose up --build
```

### API not responding

```bash
# Verify container is running
docker ps

# Check API logs
docker-compose logs api

# Restart API
docker-compose restart api
```

### Tests failing

```bash
# Clear pytest cache
rm -rf .pytest_cache

# Run with verbose output
pytest tests/ -vv --tb=short
```

---

## Architecture Diagram Quick Reference

```
Client
  ↓
POST /query (SSE)
  ↓
FastAPI Server
  ├─ Orchestrator (coming Phase 2)
  ├─ Shared Context (CENTRAL HUB)
  └─ Tool Router
        ├─ Web Search
        ├─ Python Sandbox
        ├─ NL-to-SQL
        └─ Self-Reflection
  ↓
Database (PostgreSQL + pgvector)
  ├─ jobs
  ├─ traces
  ├─ tool_calls
  └─ eval_runs
  ↓
Celery Workers (async tasks)
  └─ Redis (broker/cache)
```

---

## What's Working Now (Phase 1)

✅ API health checks  
✅ SSE streaming infrastructure  
✅ Database models and persistence  
✅ Context budget tracking  
✅ Structured logging  
✅ Trace recording  

## What's Coming (Phase 2)

⏳ Decomposition agent  
⏳ Retrieval agent (multi-hop)  
⏳ Critique agent (sentence-level)  
⏳ Synthesis agent  
⏳ Real tool implementations  
⏳ LLM orchestration logic  

---

## Further Reading

- [README.md](README.md) — Full architecture
- [docs/architecture_decisions.md](docs/architecture_decisions.md) — Design rationale
- [docs/error_analysis.md](docs/error_analysis.md) — Known issues
- [PHASE_1_COMPLETION_SUMMARY.md](PHASE_1_COMPLETION_SUMMARY.md) — What was built
