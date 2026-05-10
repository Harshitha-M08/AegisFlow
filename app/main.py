"""
Main FastAPI application and API routes with orchestration integration.
"""

from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
import uuid
import json
from datetime import datetime
from typing import AsyncGenerator

from app.db.session import get_db, init_db
from app.logging.structured_logger import setup_structlog, get_logger
from app.schemas.shared_context import SharedContext, OrchestrationState
from app.context.budget import ContextBudgetManager
from app.orchestration.orchestrator import DynamicOrchestrator
from app.agents.decomposition import DecompositionAgent
from app.agents.retrieval import RetrievalAgent
from app.agents.critique import CritiqueAgent
from app.agents.synthesis import SynthesisAgent
from app.agents.compression import CompressionAgent
from app.tools.executor import ToolExecutor

# Initialize logging
setup_structlog()
logger = get_logger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Self-Auditing Multi-Agent Reliability System",
    description="Production-grade AI orchestration platform",
    version="0.1.0"
)


@app.on_event("startup")
async def startup_event():
    """Initialize database on startup."""
    logger.info("msg", "Starting up - initializing database")
    init_db()


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat()
    }


@app.post("/query")
async def query_endpoint(
    query: dict,
    db: Session = Depends(get_db)
) -> StreamingResponse:
    """
    Main query endpoint with SSE streaming.
    
    Orchestrates all agents through DynamicOrchestrator.
    Streams live updates for: decomposition, retrieval, critique,
    synthesis, and compression decisions.
    """
    job_id = str(uuid.uuid4())
    user_query = query.get("query", "")
    
    if not user_query:
        raise HTTPException(status_code=400, detail="Query is required")
    
    logger.info(
        "query_received",
        job_id=job_id,
        query_hash=hash(user_query)
    )
    
    # Initialize shared context
    context = SharedContext(
        job_id=job_id,
        user_query=user_query,
        orchestration_state=OrchestrationState.PENDING
    )
    
    async def event_generator() -> AsyncGenerator[str, None]:
        """Generate SSE events for orchestration."""
        
        try:
            # Signal start
            context.started_at = datetime.utcnow()
            context.orchestration_state = OrchestrationState.DECOMPOSING
            
            event = {
                "type": "orchestration_started",
                "job_id": job_id,
                "timestamp": datetime.utcnow().isoformat()
            }
            yield f"data: {json.dumps(event)}\n\n"
            
            # Log to database
            from app.db.models import Job
            job = Job(
                id=job_id,
                user_query=user_query,
                query_hash=str(hash(user_query)),
                status="processing",
                started_at=context.started_at,
                model_used=context.model_used,
                prompt_version=context.prompt_version
            )
            db.add(job)
            db.commit()
            
            logger.info(
                "orchestration_started",
                job_id=job_id,
                state=context.orchestration_state
            )
            
            # Stream current budget status
            budget_manager = ContextBudgetManager()
            budget_event = {
                "type": "budget_status",
                "job_id": job_id,
                "total_budget": budget_manager.total_budget,
                "tokens_remaining": budget_manager.get_remaining_budget(),
                "timestamp": datetime.utcnow().isoformat()
            }
            yield f"data: {json.dumps(budget_event)}\n\n"
            
            # Initialize agents
            decomposition_agent = DecompositionAgent(
                agent_id="decomposition_agent_001",
                token_budget=budget_manager.allocate_tokens("decomposition", 2000)
            )
            retrieval_agent = RetrievalAgent(
                agent_id="retrieval_agent_001",
                token_budget=budget_manager.allocate_tokens("retrieval", 8000)
            )
            critique_agent = CritiqueAgent(
                agent_id="critique_agent_001",
                token_budget=budget_manager.allocate_tokens("critique", 5000)
            )
            synthesis_agent = SynthesisAgent(
                agent_id="synthesis_agent_001",
                token_budget=budget_manager.allocate_tokens("synthesis", 4000)
            )
            compression_agent = CompressionAgent(
                agent_id="compression_agent_001",
                token_budget=budget_manager.allocate_tokens("compression", 1000)
            )
            
            # Initialize orchestrator with all agents
            orchestrator = DynamicOrchestrator(
                orchestrator_id="main_orchestrator",
                decomposition_agent=decomposition_agent,
                retrieval_agent=retrieval_agent,
                critique_agent=critique_agent,
                synthesis_agent=synthesis_agent,
                compression_agent=compression_agent,
                tool_executor=ToolExecutor(),
                db_session=db
            )
            
            logger.info(
                "agents_initialized",
                job_id=job_id,
                agents_count=5
            )
            
            # Stream agent initialization status
            agent_event = {
                "type": "agents_initialized",
                "job_id": job_id,
                "agents": ["decomposition", "retrieval", "critique", "synthesis", "compression"],
                "timestamp": datetime.utcnow().isoformat()
            }
            yield f"data: {json.dumps(agent_event)}\n\n"
            
            # Run orchestration loop
            context = await orchestrator.execute(context)
            
            # Stream routing decisions
            for routing_decision in orchestrator.routing_history:
                routing_event = {
                    "type": "routing_decision",
                    "job_id": job_id,
                    "agent_selected": routing_decision.get("agent_id"),
                    "reasoning": routing_decision.get("reasoning"),
                    "confidence": routing_decision.get("confidence"),
                    "iteration": routing_decision.get("iteration"),
                    "timestamp": datetime.utcnow().isoformat()
                }
                yield f"data: {json.dumps(routing_event)}\n\n"
                
                logger.info(
                    "agent_executed",
                    job_id=job_id,
                    agent=routing_decision.get("agent_id"),
                    iteration=routing_decision.get("iteration")
                )
            
            # Update context state to completed
            context.orchestration_state = OrchestrationState.COMPLETED
            context.ended_at = datetime.utcnow()
            
            # Extract results from context
            final_answer = context.final_answer or "No answer generated"
            overall_confidence = context.overall_confidence or 0.0
            total_tokens = context.total_tokens_used or 0
            
            # Stream completion event with results
            completion_event = {
                "type": "orchestration_completed",
                "job_id": job_id,
                "state": context.orchestration_state.value,
                "answer": final_answer,
                "confidence": overall_confidence,
                "tokens_used": total_tokens,
                "iterations": len(orchestrator.routing_history),
                "execution_time_ms": (context.ended_at - context.started_at).total_seconds() * 1000,
                "timestamp": datetime.utcnow().isoformat()
            }
            yield f"data: {json.dumps(completion_event)}\n\n"
            
            # Update job status in database
            db.query(Job).filter(Job.id == job_id).update({
                "status": "completed",
                "ended_at": context.ended_at,
                "final_answer": final_answer,
                "overall_confidence": overall_confidence,
                "total_tokens_used": total_tokens
            })
            db.commit()
            
            logger.info(
                "query_completed",
                job_id=job_id,
                confidence=overall_confidence,
                tokens_used=total_tokens
            )
            
        except Exception as e:
            logger.exception(
                "orchestration_error",
                job_id=job_id,
                error=str(e)
            )
            
            # Update job to failed state
            db.query(Job).filter(Job.id == job_id).update({
                "status": "failed",
                "ended_at": datetime.utcnow()
            })
            db.commit()
            
            error_event = {
                "type": "error",
                "job_id": job_id,
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat()
            }
            yield f"data: {json.dumps(error_event)}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream"
    )


@app.get("/trace/{job_id}")
async def get_trace_endpoint(job_id: str, db: Session = Depends(get_db)):
    """
    Retrieve full execution trace for a job.
    
    Returns all orchestration decisions, tool calls, retries, etc.
    """
    from app.db.models import Job, Trace
    
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    traces = db.query(Trace).filter(Trace.job_id == job_id).order_by(Trace.sequence_number).all()
    
    logger.info(
        "trace_retrieved",
        job_id=job_id,
        trace_count=len(traces)
    )
    
    return {
        "job_id": job_id,
        "query": job.user_query,
        "status": job.status,
        "final_answer": job.final_answer,
        "overall_confidence": job.overall_confidence,
        "total_tokens_used": job.total_tokens_used,
        "traces": [
            {
                "sequence": t.sequence_number,
                "event_type": t.event_type,
                "agent_id": t.agent_id,
                "decision_reasoning": t.decision_reasoning,
                "confidence": t.confidence_score,
                "latency_ms": t.latency_ms,
                "tokens_consumed": t.tokens_consumed,
                "timestamp": t.timestamp.isoformat()
            }
            for t in traces
        ],
        "created_at": job.created_at.isoformat(),
        "completed_at": job.ended_at.isoformat() if job.ended_at else None
    }


@app.get("/evals/latest")
async def get_latest_evals(db: Session = Depends(get_db)):
    """Get latest evaluation summary."""
    from app.db.models import EvalRun, EvalScore
    
    latest_evals = db.query(EvalRun).order_by(EvalRun.created_at.desc()).limit(10).all()
    
    summary = {
        "eval_count": len(latest_evals),
        "latest_runs": []
    }
    
    for eval_run in latest_evals:
        scores = db.query(EvalScore).filter(EvalScore.eval_run_id == eval_run.id).all()
        summary["latest_runs"].append({
            "eval_id": eval_run.id,
            "category": eval_run.eval_category,
            "query": eval_run.query[:100],
            "scores": [
                {
                    "dimension": s.dimension,
                    "score": s.numeric_score,
                    "explanation": s.explanation
                }
                for s in scores
            ]
        })
    
    logger.info(
        "evals_retrieved",
        eval_count=len(latest_evals)
    )
    
    return summary


@app.post("/prompt/review")
async def review_prompt(review_data: dict, db: Session = Depends(get_db)):
    """Approve or reject prompt rewrites."""
    from app.db.models import PromptReview, PromptVersion
    
    version_id = review_data.get("version_id")
    decision = review_data.get("decision")  # approved or rejected
    reasoning = review_data.get("reasoning", "")
    
    if decision not in ["approved", "rejected"]:
        raise HTTPException(status_code=400, detail="Invalid decision")
    
    version = db.query(PromptVersion).filter(PromptVersion.id == version_id).first()
    if not version:
        raise HTTPException(status_code=404, detail="Version not found")
    
    review = PromptReview(
        id=str(uuid.uuid4()),
        prompt_version_id=version_id,
        decision=decision,
        reasoning=reasoning
    )
    
    db.add(review)
    db.commit()
    
    logger.info(
        "prompt_reviewed",
        version_id=version_id,
        decision=decision
    )
    
    return {
        "review_id": review.id,
        "version_id": version_id,
        "decision": decision
    }


@app.post("/evals/rerun")
async def rerun_evals(rerun_data: dict, db: Session = Depends(get_db)):
    """Rerun failed evaluation cases."""
    from app.db.models import EvalRun
    
    eval_ids = rerun_data.get("eval_ids", [])
    
    if not eval_ids:
        raise HTTPException(status_code=400, detail="No eval IDs provided")
    
    evals_to_rerun = db.query(EvalRun).filter(EvalRun.id.in_(eval_ids)).all()
    
    logger.info(
        "evals_rerun_started",
        eval_count=len(evals_to_rerun)
    )
    
    return {
        "rerun_count": len(evals_to_rerun),
        "eval_ids": [e.id for e in evals_to_rerun],
        "status": "queued"
    }


@app.get("/")
async def root():
    """API documentation."""
    return {
        "name": "Self-Auditing Multi-Agent Reliability System",
        "version": "0.1.0",
        "endpoints": {
            "/health": "Health check",
            "/query": "POST - Stream orchestration with SSE",
            "/trace/{job_id}": "GET - Full execution trace",
            "/evals/latest": "GET - Latest evaluation results",
            "/prompt/review": "POST - Approve/reject prompt rewrites",
            "/evals/rerun": "POST - Rerun evaluation cases"
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
