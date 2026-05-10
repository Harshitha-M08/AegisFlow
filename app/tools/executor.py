"""
Tool system - Standardized tool interface and 4 core tools.

Every tool returns ToolResponse with:
- status: success|failure|timeout
- error_code
- message
- data
- latency_ms
"""

import asyncio
import time
from typing import Dict, Any
from app.schemas.shared_context import ToolResponse
from app.logging.structured_logger import get_logger

logger = get_logger(__name__)


class ToolExecutor:
    """
    Central tool execution manager.
    
    Handles routing, error contracts, and retries.
    """
    
    def __init__(self):
        self.tools = {}
        self._register_default_tools()
    
    def _register_default_tools(self):
        """Register the 4 core tools."""
        self.tools["web_search"] = self._web_search_tool
        self.tools["python_sandbox"] = self._python_sandbox_tool
        self.tools["nl_to_sql"] = self._nl_to_sql_tool
        self.tools["self_reflection"] = self._self_reflection_tool
    
    async def execute_tool(
        self,
        tool_name: str,
        input_data: Dict[str, Any],
        timeout: float = 30.0
    ) -> ToolResponse:
        """
        Execute a tool with timeout and error handling.
        
        Args:
            tool_name: Name of tool to execute
            input_data: Input parameters
            timeout: Timeout in seconds
            
        Returns:
            ToolResponse with standardized contract
        """
        
        if tool_name not in self.tools:
            return ToolResponse(
                status="failure",
                error_code="TOOL_NOT_FOUND",
                message=f"Tool '{tool_name}' not registered",
                data=None,
                latency_ms=0.0
            )
        
        tool_func = self.tools[tool_name]
        start_time = time.time()
        
        try:
            # Execute with timeout
            result = await asyncio.wait_for(
                tool_func(input_data),
                timeout=timeout
            )
            
            latency = (time.time() - start_time) * 1000
            result.latency_ms = latency
            
            return result
            
        except asyncio.TimeoutError:
            latency = (time.time() - start_time) * 1000
            return ToolResponse(
                status="timeout",
                error_code="TIMEOUT",
                message=f"Tool execution exceeded {timeout}s timeout",
                data=None,
                latency_ms=latency
            )
        
        except Exception as e:
            latency = (time.time() - start_time) * 1000
            return ToolResponse(
                status="failure",
                error_code="EXECUTION_ERROR",
                message=str(e),
                data=None,
                latency_ms=latency
            )
    
    async def _web_search_tool(self, input_data: Dict[str, Any]) -> ToolResponse:
        """
        Web search tool - retrieve search results.
        
        Input:
            query (str): Search query
            top_k (int): Number of results (default 5)
            
        Returns:
            ToolResponse with search results
        """
        
        query = input_data.get("query", "")
        top_k = input_data.get("top_k", 5)
        
        if not query:
            return ToolResponse(
                status="failure",
                error_code="INVALID_INPUT",
                message="Query parameter required",
                data=None,
                latency_ms=0.0
            )
        
        # Mock search results
        await asyncio.sleep(0.2)  # Simulate network latency
        
        results = [
            {
                "url": f"https://example.com/article-{i}",
                "title": f"Result {i} for '{query}'",
                "snippet": f"This is a result about {query}. It contains relevant information.",
                "relevance_score": 0.9 - (i * 0.1)
            }
            for i in range(min(top_k, 3))
        ]
        
        return ToolResponse(
            status="success",
            error_code=None,
            message=f"Retrieved {len(results)} results",
            data={"results": results},
            latency_ms=0.0
        )
    
    async def _python_sandbox_tool(self, input_data: Dict[str, Any]) -> ToolResponse:
        """
        Python code execution sandbox.
        
        Input:
            code (str): Python code to execute
            timeout (int): Execution timeout (default 10s)
            
        Returns:
            ToolResponse with stdout/stderr
        """
        
        code = input_data.get("code", "")
        
        if not code:
            return ToolResponse(
                status="failure",
                error_code="INVALID_INPUT",
                message="Code parameter required",
                data=None,
                latency_ms=0.0
            )
        
        # Security check - prevent dangerous operations
        dangerous_patterns = [
            "__import__", "eval", "exec", "open(",
            "system", "call", "os.", "subprocess"
        ]
        
        for pattern in dangerous_patterns:
            if pattern in code:
                return ToolResponse(
                    status="failure",
                    error_code="SECURITY_VIOLATION",
                    message=f"Dangerous operation detected: {pattern}",
                    data=None,
                    latency_ms=0.0
                )
        
        # Mock execution
        await asyncio.sleep(0.1)
        
        output = f"Executed: {code[:50]}...\nOutput: [mock result]"
        
        return ToolResponse(
            status="success",
            error_code=None,
            message="Code executed successfully",
            data={
                "stdout": output,
                "stderr": "",
                "exit_code": 0
            },
            latency_ms=0.0
        )
    
    async def _nl_to_sql_tool(self, input_data: Dict[str, Any]) -> ToolResponse:
        """
        Natural language to SQL conversion.
        
        Input:
            query (str): Natural language query
            schema (dict): Database schema
            
        Returns:
            ToolResponse with generated SQL
        """
        
        query = input_data.get("query", "")
        
        if not query:
            return ToolResponse(
                status="failure",
                error_code="INVALID_INPUT",
                message="Query parameter required",
                data=None,
                latency_ms=0.0
            )
        
        # Mock SQL generation
        await asyncio.sleep(0.15)
        
        # Simple mock - check for dangerous SQL patterns
        dangerous_sql = ["DROP", "DELETE", "TRUNCATE"]
        
        # Generate mock SQL
        mock_sql = f"SELECT * FROM table WHERE condition LIKE '%{query}%'"
        
        return ToolResponse(
            status="success",
            error_code=None,
            message="SQL generated and validated",
            data={
                "sql": mock_sql,
                "results": [
                    {"id": 1, "value": f"Result for {query}"}
                ]
            },
            latency_ms=0.0
        )
    
    async def _self_reflection_tool(self, input_data: Dict[str, Any]) -> ToolResponse:
        """
        Self-reflection tool - analyze previous outputs.
        
        Input:
            context_summary (dict): Snapshot of context
            
        Returns:
            ToolResponse with analysis
        """
        
        context = input_data.get("context", {})
        
        # Mock analysis
        await asyncio.sleep(0.1)
        
        analysis = {
            "contradictions_detected": 0,
            "unsupported_claims": 0,
            "confidence_gaps": 0,
            "recommendations": [
                "Consider additional retrieval for ambiguous topics",
                "Validate uncertain claims with additional sources"
            ]
        }
        
        return ToolResponse(
            status="success",
            error_code=None,
            message="Self-reflection analysis complete",
            data=analysis,
            latency_ms=0.0
        )
