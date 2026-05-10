"""
Main FastAPI application and API routes.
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
    
    Streams live orchestration updates back to client.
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
            
            # Placeholder: Will be filled by orchestrator in Phase 2
            completion_event = {
                "type": "orchestration_completed",
                "job_id": job_id,
                "state": context.orchestration_state.value,
                "timestamp": datetime.utcnow().isoformat()
            }
            yield f"data: {json.dumps(completion_event)}\n\n"
            
            # Update job status
            db.query(Job).filter(Job.id == job_id).update({
                "status": "completed",
                "ended_at": datetime.utcnow()
            })
            db.commit()
            
            logger.info(
                "query_completed",
                job_id=job_id
            )
            
        except Exception as e:
            logger.exception(
                "orchestration_error",
                job_id=job_id,
                error=str(e)
            )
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
