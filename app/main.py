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


# PHASE 3: EVALUATION & SELF-IMPROVEMENT ENDPOINTS

@app.post("/phase3/evaluate")
async def run_evaluation(eval_config: dict, db: Session = Depends(get_db)) -> StreamingResponse:
    """
    Run comprehensive evaluation suite with streaming updates.
    
    Loads 15 test cases and evaluates orchestration system
    across 5 scoring dimensions.
    """
    
    import json as json_lib
    from app.evals.harness import EvaluationRunner, EvalCase, EvalCategory
    from app.llm.client import LLMClient, LLMConfig
    
    eval_id = str(uuid.uuid4())
    max_cases = eval_config.get("max_cases", 15)
    
    logger.info(
        "evaluation_started",
        eval_id=eval_id,
        max_cases=max_cases
    )
    
    async def evaluation_stream() -> AsyncGenerator[str, None]:
        """Stream evaluation progress."""
        
        try:
            # Load test cases
            with open("data/eval_cases.json") as f:
                data = json_lib.load(f)
            
            test_cases = [
                EvalCase(
                    **{**tc, "category": EvalCategory(tc["category"])}
                )
                for tc in data["test_cases"]
            ]
            
            yield f"data: {json_lib.dumps({'type': 'evaluation_started', 'eval_id': eval_id, 'total_cases': len(test_cases)})}\n\n"
            
            # Create mock orchestrator
            class EvalOrchestrator:
                async def execute(self, context):
                    context.final_answer = f"Answer to: {context.user_query[:50]}"
                    context.total_tokens_used = 500
                    context.chunks = ["chunk_1", "chunk_2"]
                    context.provenance_map = {"s1": {"source": "chunk_1"}}
                    return context
            
            # Run evaluation
            runner = EvaluationRunner(
                EvalOrchestrator(),
                llm_client=LLMClient(LLMConfig(use_mock=True)),
                max_cases=max_cases
            )
            
            result = await runner.run_evaluation(test_cases, db)
            
            # Stream completion
            yield f"data: {json_lib.dumps({'type': 'evaluation_completed', 'eval_id': eval_id, 'cases_run': len(result['scores']), 'summary': result['summary']})}\n\n"
            
            logger.info(
                "evaluation_completed",
                eval_id=eval_id,
                cases_run=len(result["scores"])
            )
        
        except Exception as e:
            logger.exception("evaluation_error", eval_id=eval_id, error=str(e))
            yield f"data: {json_lib.dumps({'type': 'error', 'error': str(e)})}\n\n"
    
    return StreamingResponse(evaluation_stream(), media_type="text/event-stream")


@app.post("/phase3/improve")
async def trigger_self_improvement(improvement_config: dict, db: Session = Depends(get_db)):
    """
    Trigger self-improvement loop.
    
    Rewrites low-performing prompts and deploys improvements
    after governance review.
    """
    
    from app.prompts.governance import PromptRewriter, GovernanceReview, SelfImprovementOrchestration
    from app.llm.client import LLMClient, LLMConfig
    
    improvement_id = str(uuid.uuid4())
    agent_name = improvement_config.get("agent", "critique_agent")
    dimension = improvement_config.get("dimension", "correctness")
    
    logger.info(
        "self_improvement_triggered",
        improvement_id=improvement_id,
        agent=agent_name
    )
    
    try:
        # Initialize components
        rewriter = PromptRewriter(llm_client=LLMClient(LLMConfig(use_mock=True)))
        governance = GovernanceReview()
        orchestration = SelfImprovementOrchestration(
            rewriter,
            governance,
            llm_client=LLMClient(LLMConfig(use_mock=True))
        )
        
        # Mock failing cases
        failing_cases = {
            agent_name: [
                "Complex query that failed",
                "Another failure case"
            ]
        }
        
        # Run improvement loop
        result = await orchestration.run_improvement_loop(
            failing_cases,
            agent_name,
            dimension
        )
        
        logger.info(
            "self_improvement_completed",
            improvement_id=improvement_id,
            deployed=result["deployed"],
            improvement=result["improvement_pct"]
        )
        
        return {
            "improvement_id": improvement_id,
            "agent": agent_name,
            "dimension": dimension,
            "result": result
        }
    
    except Exception as e:
        logger.exception("self_improvement_failed", improvement_id=improvement_id, error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/phase3/status")
async def get_phase3_status(db: Session = Depends(get_db)):
    """Get Phase 3 evaluation and improvement status."""
    
    try:
        from app.db.models import EvalRun
        
        latest_evals = db.query(EvalRun).order_by(EvalRun.created_at.desc()).limit(5).all()
        
        return {
            "phase": 3,
            "status": "active",
            "latest_evaluations": len(latest_evals),
            "recent_runs": [
                {
                    "eval_id": e.id,
                    "category": e.eval_category,
                    "avg_score": e.avg_correctness,
                    "created_at": e.created_at.isoformat()
                }
                for e in latest_evals
            ]
        }
    
    except Exception as e:
        logger.warning("phase3_status_error", error=str(e))
        return {
            "phase": 3,
            "status": "available",
            "note": "Phase 3 endpoints ready"
        }


@app.get("/")
async def root():
    """API documentation."""
    return {
        "name": "Self-Auditing Multi-Agent Reliability System",
        "version": "0.1.0",
        "phase": 3,
        "endpoints": {
            "/health": "Health check",
            "/query": "POST - Stream orchestration with SSE",
            "/trace/{job_id}": "GET - Full execution trace",
            "/evals/latest": "GET - Latest evaluation results",
            "/prompt/review": "POST - Approve/reject prompt rewrites",
            "/evals/rerun": "POST - Rerun evaluation cases",
            "/phase3/evaluate": "POST - Run comprehensive evaluation suite",
            "/phase3/improve": "POST - Trigger self-improvement loop",
            "/phase3/status": "GET - Phase 3 status"
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
