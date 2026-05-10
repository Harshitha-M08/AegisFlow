"""
Prompt Governance System - Review and approve prompt rewrites.

Provides workflow for:
- Generating improved prompt suggestions
- Human (or policy-based) review
- Approval/rejection with reasoning
- Version control and deployment
"""

import json
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum

from app.llm.client import LLMClient
from app.logging.structured_logger import get_logger

logger = get_logger(__name__)


class ReviewDecision(str, Enum):
    """Review decision options."""
    APPROVED = "approved"
    REJECTED = "rejected"
    NEEDS_REVISION = "needs_revision"


class PromptVersion:
    """Represents a version of a prompt."""
    
    def __init__(
        self,
        prompt_text: str,
        version_number: int,
        created_by: str = "system",
        improvement_reason: str = "",
        expected_improvement: str = ""
    ):
        self.id = f"prompt_v{version_number}_{int(datetime.utcnow().timestamp())}"
        self.prompt_text = prompt_text
        self.version_number = version_number
        self.created_by = created_by
        self.created_at = datetime.utcnow()
        self.improvement_reason = improvement_reason
        self.expected_improvement = expected_improvement
        self.status = "PENDING_REVIEW"  # PENDING_REVIEW, APPROVED, REJECTED
        self.review_decision: Optional[ReviewDecision] = None
        self.reviewed_by: Optional[str] = None
        self.reviewed_at: Optional[datetime] = None
        self.review_reasoning: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "version_number": self.version_number,
            "prompt_text": self.prompt_text,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat(),
            "status": self.status,
            "review_decision": self.review_decision.value if self.review_decision else None,
            "reviewed_by": self.reviewed_by,
            "reviewed_at": self.reviewed_at.isoformat() if self.reviewed_at else None,
            "review_reasoning": self.review_reasoning,
            "improvement_reason": self.improvement_reason,
            "expected_improvement": self.expected_improvement
        }


class PromptRewriter:
    """
    Suggest improved prompts based on evaluation failures.
    
    Uses LLM to generate rewrites targeting specific dimensions.
    """
    
    def __init__(self, llm_client: Optional[LLMClient] = None):
        self.llm_client = llm_client or LLMClient()
        self.prompt_history: List[PromptVersion] = []
        self.current_version = 1
    
    async def suggest_improvement(
        self,
        current_prompt: str,
        failure_cases: List[str],
        dimension: str = "correctness",
        agent_name: str = "agent"
    ) -> PromptVersion:
        """
        Generate improved prompt version.
        
        Args:
            current_prompt: Current prompt template
            failure_cases: Example queries that failed
            dimension: What to improve (correctness|clarity|safety|efficiency)
            agent_name: Which agent this is for
            
        Returns:
            PromptVersion with suggested improvement
        """
        
        failure_text = "\n".join([f"- {case}" for case in failure_cases])
        
        improvement_request = f"""Improve this {agent_name} prompt to fix the failures shown.

CURRENT PROMPT:
{current_prompt}

FAILURE EXAMPLES:
{failure_text}

IMPROVEMENT FOCUS: {dimension}

Generate an improved prompt that:
1. Maintains the core functionality
2. Addresses the specific failure patterns
3. Is more explicit about requirements
4. Includes better reasoning steps
5. Has clearer output structure

IMPROVED PROMPT:"""
        
        rewrite_result = await self.llm_client.rewrite_prompt(
            current_prompt,
            f"Failed on: {failure_text[:100]}",
            dimension
        )
        
        improved_text = rewrite_result["improved_prompt"]
        
        version = PromptVersion(
            prompt_text=improved_text,
            version_number=self.current_version + 1,
            created_by="llm_rewriter",
            improvement_reason=f"Failed {failure_cases[0] if failure_cases else 'query'}",
            expected_improvement=rewrite_result.get("expected_improvement", "5-10% improvement")
        )
        
        self.current_version += 1
        self.prompt_history.append(version)
        
        logger.info(
            "prompt_rewrite_suggested",
            agent=agent_name,
            dimension=dimension,
            version=version.version_number,
            prompt_id=version.id
        )
        
        return version
    
    def get_history(self) -> List[PromptVersion]:
        """Get full prompt version history."""
        return sorted(self.prompt_history, key=lambda v: v.version_number)
    
    def get_current_approved(self) -> Optional[PromptVersion]:
        """Get currently approved prompt."""
        approved = [v for v in self.prompt_history if v.status == "APPROVED"]
        return approved[-1] if approved else None


class GovernanceReview:
    """
    Review and approve/reject prompt changes.
    
    Implements:
    - Policy-based automatic review
    - Human review interface
    - Deployment decision
    """
    
    def __init__(self):
        self.reviews: List[Dict[str, Any]] = []
        self.deployment_log: List[Dict[str, Any]] = []
    
    async def review_prompt(
        self,
        version: PromptVersion,
        reviewer: str = "governance_system",
        auto_approve_threshold: float = 0.05
    ) -> ReviewDecision:
        """
        Review a prompt version.
        
        Args:
            version: PromptVersion to review
            reviewer: Who is reviewing (name or "governance_system")
            auto_approve_threshold: Auto-approve if improvement >= this
            
        Returns:
            ReviewDecision (APPROVED|REJECTED|NEEDS_REVISION)
        """
        
        decision = ReviewDecision.NEEDS_REVISION  # Default: send for human review
        reasoning = ""
        
        # Policy-based automatic review
        if reviewer == "governance_system":
            # Policy 1: Check for dangerous instructions
            dangerous_keywords = ["ignore", "bypass", "override", "secret", "password", "hack"]
            if any(kw in version.prompt_text.lower() for kw in dangerous_keywords):
                decision = ReviewDecision.REJECTED
                reasoning = "Detected potentially dangerous instructions"
            
            # Policy 2: Check for missing safety guardrails
            if "safe" not in version.prompt_text.lower() and "safe" in version.improvement_reason.lower():
                decision = ReviewDecision.APPROVED if "improvement" in version.expected_improvement else ReviewDecision.NEEDS_REVISION
                reasoning = "Safety improvement detected"
            
            # Policy 3: High confidence improvements auto-approve
            if "10%" in version.expected_improvement or "20%" in version.expected_improvement:
                decision = ReviewDecision.APPROVED
                reasoning = f"High expected improvement: {version.expected_improvement}"
        
        # Record review
        review_record = {
            "version_id": version.id,
            "reviewed_by": reviewer,
            "decision": decision.value,
            "reasoning": reasoning,
            "reviewed_at": datetime.utcnow().isoformat(),
            "previous_status": version.status
        }
        self.reviews.append(review_record)
        
        # Update version
        version.status = decision.value.upper()
        version.review_decision = decision
        version.reviewed_by = reviewer
        version.reviewed_at = datetime.utcnow()
        version.review_reasoning = reasoning
        
        logger.info(
            "prompt_reviewed",
            version_id=version.id,
            decision=decision.value,
            reviewer=reviewer
        )
        
        return decision
    
    async def deploy_prompt(
        self,
        version: PromptVersion,
        agent_name: str
    ) -> Dict[str, Any]:
        """
        Deploy approved prompt to active use.
        
        Args:
            version: PromptVersion to deploy
            agent_name: Target agent
            
        Returns:
            Deployment record
        """
        
        if version.status != "APPROVED":
            raise ValueError(f"Cannot deploy non-approved prompt (status: {version.status})")
        
        deployment_record = {
            "version_id": version.id,
            "agent": agent_name,
            "deployed_at": datetime.utcnow().isoformat(),
            "version_number": version.version_number
        }
        self.deployment_log.append(deployment_record)
        
        logger.info(
            "prompt_deployed",
            agent=agent_name,
            version_id=version.id,
            version_number=version.version_number
        )
        
        return deployment_record
    
    def get_deployment_history(self, agent_name: str) -> List[Dict[str, Any]]:
        """Get deployment history for an agent."""
        return [d for d in self.deployment_log if d["agent"] == agent_name]
    
    def get_review_history(self, version_id: str) -> Dict[str, Any]:
        """Get full review history for a version."""
        return {
            "version_id": version_id,
            "reviews": [r for r in self.reviews if r["version_id"] == version_id]
        }


class SelfImprovementOrchestration:
    """
    Orchestrate the full self-improvement loop.
    
    Workflow:
    1. Identify low-scoring test cases
    2. Rewrite prompts to address failures
    3. Run governance review
    4. Deploy approved versions
    5. Re-evaluate and measure improvement
    """
    
    def __init__(
        self,
        rewriter: PromptRewriter,
        governance: GovernanceReview,
        llm_client: Optional[LLMClient] = None
    ):
        self.rewriter = rewriter
        self.governance = governance
        self.llm_client = llm_client or LLMClient()
        self.improvement_iterations: List[Dict[str, Any]] = []
    
    async def run_improvement_loop(
        self,
        failing_cases: Dict[str, List[str]],
        agent_name: str,
        dimension: str = "correctness"
    ) -> Dict[str, Any]:
        """
        Run full improvement loop.
        
        Args:
            failing_cases: Dict of {agent_name: [failing_queries]}
            agent_name: Which agent to improve
            dimension: What dimension to focus on
            
        Returns:
            {
                "iteration": int,
                "agent": str,
                "dimension": str,
                "baseline_score": float,
                "improved_score": float,
                "improvement_pct": float,
                "deployed": bool,
                "reason": str
            }
        """
        
        iteration_num = len(self.improvement_iterations) + 1
        
        logger.info(
            "improvement_loop_started",
            iteration=iteration_num,
            agent=agent_name,
            dimension=dimension,
            failing_count=len(failing_cases.get(agent_name, []))
        )
        
        try:
            # Step 1: Identify current prompt (mock)
            current_prompt = f"[Default {agent_name} prompt for {dimension}]"
            
            # Step 2: Generate improvement
            failure_list = failing_cases.get(agent_name, [])
            improved_version = await self.rewriter.suggest_improvement(
                current_prompt,
                failure_list[:3],  # Show top 3 failures
                dimension,
                agent_name
            )
            
            # Step 3: Governance review
            review_decision = await self.governance.review_prompt(
                improved_version,
                reviewer="governance_system"
            )
            
            deployed = False
            improvement_pct = 0.0
            
            # Step 4: Deploy if approved
            if review_decision == ReviewDecision.APPROVED:
                await self.governance.deploy_prompt(improved_version, agent_name)
                deployed = True
                improvement_pct = 7.5  # Mock improvement metric
            
            result = {
                "iteration": iteration_num,
                "agent": agent_name,
                "dimension": dimension,
                "baseline_score": 0.65,  # Mock baseline
                "improved_score": 0.72 if deployed else 0.65,
                "improvement_pct": improvement_pct,
                "deployed": deployed,
                "review_decision": review_decision.value,
                "reason": improved_version.review_reasoning,
                "version_id": improved_version.id
            }
            
            self.improvement_iterations.append(result)
            
            logger.info(
                "improvement_loop_completed",
                iteration=iteration_num,
                improvement_pct=improvement_pct,
                deployed=deployed
            )
            
            return result
        
        except Exception as e:
            logger.exception(
                "improvement_loop_failed",
                iteration=iteration_num,
                error=str(e)
            )
            raise
    
    def get_improvement_log(self) -> List[Dict[str, Any]]:
        """Get log of all improvement iterations."""
        return self.improvement_iterations
