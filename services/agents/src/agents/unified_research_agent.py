"""
Unified Research Agent - Simplified research and analytics agent.

Replaces:
- ResearchAgent (2500+ lines)
- AnalyticsAgent (900+ lines)

Key Simplifications:
- Uses MCP Gateway for ALL integrations (no inline tool functions)
- Clear 4-stage pipeline: Plan → Gather → Analyze → Synthesize
- Two modes: research (RAG + integrations) and analytics (database)
- ~500 lines instead of ~3400 lines (85% reduction)
"""

import os
import json
import httpx
import asyncio
import logging
from typing import Any, Optional
from pathlib import Path
from dataclasses import dataclass
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate

import sys
_agent_framework_path = str(Path(__file__).parent.parent.parent.parent.parent / "packages" / "agent-framework" / "src")
if _agent_framework_path not in sys.path:
    sys.path.insert(0, _agent_framework_path)

from identity.card import Skill, TrustLevel, ActionType
from base.agent import BaseAgent, AgentResult, AgentContext

from ..llm_factory import create_llm_settings

logger = logging.getLogger(__name__)

# Service URLs
RAG_SERVICE_URL = os.getenv("RAG_SERVICE_URL", "http://localhost:8002")
MCP_GATEWAY_URL = os.getenv("MCP_GATEWAY_URL", "http://localhost:8005")


# ==================== OUTPUT SCHEMAS ====================

class ResearchPlan(BaseModel):
    """Plan for research execution."""
    query_understanding: str = Field(description="Understanding of the user's query")
    information_needed: list[str] = Field(description="List of information to gather")
    sources_to_check: list[str] = Field(description="Sources: rag, gmail, slack, github, database, web")
    approach: str = Field(description="Brief approach description")


class ResearchResult(BaseModel):
    """Final research result."""
    answer: str = Field(description="Comprehensive answer to the query")
    key_findings: list[str] = Field(description="Key findings")
    sources: list[str] = Field(description="Sources used")
    confidence: str = Field(description="Confidence level: high, medium, low")


class AnalyticsResult(BaseModel):
    """Analytics query result."""
    summary: str = Field(description="Summary of findings")
    data: list[dict] = Field(description="Query results")
    insights: list[str] = Field(description="Key insights from data")
    query_used: str = Field(description="SQL or query used")


# ==================== CONFIG ====================

@dataclass
class ResearchConfig:
    """Configuration for research execution."""
    mode: str = "research"  # research | analytics
    depth: str = "standard"  # quick (1 source) | standard (3 sources) | deep (all sources)
    max_sources: int = 5
    include_rag: bool = True
    include_integrations: bool = True
    timeout_seconds: float = 60.0


# ==================== UNIFIED AGENT ====================

class UnifiedResearchAgent(BaseAgent):
    """
    Simplified research and analytics agent.
    
    Usage:
        # Research mode (RAG + integrations)
        agent = UnifiedResearchAgent()
        result = await agent.execute({
            "query": "What did we discuss about Q4 targets?",
            "mode": "research",
            "session_id": "session_123",
            "user_id": "user_456",
            "connection_id": "conn_789"  # For user isolation
        })
        
        # Analytics mode (database queries)
        result = await agent.execute({
            "query": "Show me sales trends by region",
            "mode": "analytics",
            "database_url": "postgresql://..."
        })
        
        # Quick research (single source, fast)
        result = await agent.execute({
            "query": "Find my latest emails about project X",
            "depth": "quick"
        })
    """

    def __init__(self, config: ResearchConfig = None):
        self.config = config or ResearchConfig()
        
        skills = [
            Skill(
                name="research",
                confidence_score=0.90,
                input_types=["text/plain"],
                output_types=["application/json"],
                description="Research using RAG, integrations (Gmail, Slack, GitHub, etc.), and synthesis",
            ),
            Skill(
                name="analytics",
                confidence_score=0.85,
                input_types=["text/plain"],
                output_types=["application/json"],
                description="Database analytics with SQL generation and insights",
            ),
        ]

        super().__init__(
            name="unified-research-agent",
            agent_type="research",
            version="1.0.0",
            skills=skills,
            supported_actions=[ActionType.READ, ActionType.EXECUTE],
            trust_level=TrustLevel.VERIFIED,
            llm_settings=create_llm_settings(),
            default_temperature=0.3,
        )

    async def execute(
        self,
        input_data: Any,
        context: Optional[AgentContext] = None,
    ) -> AgentResult:
        """
        Execute research or analytics query.

        Args:
            input_data: Dict with:
                - query: The research question
                - mode: "research" or "analytics" (default: research)
                - depth: "quick", "standard", or "deep" (default: standard)
                - session_id: For RAG context
                - user_id: For integration access
                - connection_id: For user isolation (MCP calls)
                - database_url: For analytics mode

        Returns:
            AgentResult with research findings or analytics results
        """
        context = context or AgentContext()
        result = AgentResult(success=False, agent_id=self.agent_id)

        try:
            query = input_data.get("query")
            if not query:
                result.error = "No query provided"
                return result

            mode = input_data.get("mode", self.config.mode)
            depth = input_data.get("depth", self.config.depth)
            session_id = input_data.get("session_id")
            user_id = input_data.get("user_id")
            connection_id = input_data.get("connection_id")

            if mode == "analytics":
                return await self._execute_analytics(
                    query, input_data, result
                )
            else:
                return await self._execute_research(
                    query, depth, session_id, user_id, connection_id, result
                )

        except Exception as e:
            logger.exception(f"Research failed: {e}")
            result.error = str(e)
            return result

    # ==================== RESEARCH MODE ====================

    async def _execute_research(
        self,
        query: str,
        depth: str,
        session_id: str | None,
        user_id: str | None,
        connection_id: str | None,
        result: AgentResult,
    ) -> AgentResult:
        """Execute research pipeline: Plan → Gather → Analyze → Synthesize."""
        
        # Stage 1: Plan
        plan = await self._create_research_plan(query, depth)
        logger.info(f"📋 Research plan: {plan.sources_to_check}")

        # Stage 2: Gather (parallel)
        gathered = await self._gather_information(
            query, plan, session_id, user_id, connection_id
        )
        logger.info(f"📚 Gathered from {len(gathered)} sources")

        # Stage 3: Analyze & Synthesize
        research_result = await self._synthesize_findings(query, gathered)

        result.success = True
        result.data = {
            "answer": research_result.answer,
            "key_findings": research_result.key_findings,
            "sources": research_result.sources,
            "confidence": research_result.confidence,
            "sources_checked": plan.sources_to_check,
        }
        return result

    async def _create_research_plan(self, query: str, depth: str) -> ResearchPlan:
        """Create a plan for research execution."""
        prompt = ChatPromptTemplate.from_template("""
Analyze this research query and create a plan.

Query: {query}
Depth: {depth} (quick=1 source, standard=3 sources, deep=all sources)

Available sources:
- rag: Uploaded documents and knowledge base
- gmail: User's Gmail messages
- slack: Slack workspace messages
- github: GitHub repositories and code
- zoom: Zoom meetings and recordings
- database: PostgreSQL database queries

Create a focused plan. For quick depth, choose the single most relevant source.
For standard, choose up to 3 most relevant sources.
For deep, use all relevant sources.
""")
        
        llm = self._create_llm(temperature=0.0, structured_output=ResearchPlan)
        chain = prompt | llm
        return await chain.ainvoke({"query": query, "depth": depth})

    async def _gather_information(
        self,
        query: str,
        plan: ResearchPlan,
        session_id: str | None,
        user_id: str | None,
        connection_id: str | None,
    ) -> dict[str, Any]:
        """Gather information from planned sources in parallel."""
        tasks = []
        sources = plan.sources_to_check[:self.config.max_sources]

        for source in sources:
            if source == "rag" and session_id:
                tasks.append(self._query_rag(query, session_id))
            elif source == "gmail" and user_id:
                tasks.append(self._query_mcp("gmail-mcp", "list_messages", 
                    {"query": query, "max_results": 10}, connection_id))
            elif source == "slack" and user_id:
                tasks.append(self._query_mcp("slack-mcp", "search_messages",
                    {"query": query, "limit": 10}, connection_id))
            elif source == "github" and user_id:
                tasks.append(self._query_mcp("github-mcp", "search_code",
                    {"query": query}, connection_id))
            elif source == "zoom" and user_id:
                tasks.append(self._query_mcp("zoom-mcp", "list_meetings",
                    {"page_size": 10}, connection_id))

        if not tasks:
            # Fallback to RAG only
            tasks.append(self._query_rag(query, session_id))

        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        gathered = {}
        for source, res in zip(sources, results):
            if isinstance(res, Exception):
                logger.warning(f"Failed to gather from {source}: {res}")
                gathered[source] = {"error": str(res)}
            else:
                gathered[source] = res

        return gathered

    async def _query_rag(self, query: str, session_id: str | None) -> dict:
        """Query RAG service for relevant documents."""
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.post(
                    f"{RAG_SERVICE_URL}/api/query",
                    json={
                        "query": query,
                        "session_id": session_id,
                        "top_k": 5,
                    }
                )
                if response.status_code == 200:
                    return response.json()
                return {"error": f"RAG error: {response.status_code}"}
        except Exception as e:
            return {"error": str(e)}

    async def _query_mcp(
        self,
        server: str,
        tool: str,
        arguments: dict,
        connection_id: str | None,
    ) -> dict:
        """Query MCP Gateway for integration data."""
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                payload = {
                    "server": server,
                    "tool": tool,
                    "arguments": arguments,
                }
                if connection_id:
                    payload["connection_id"] = connection_id

                response = await client.post(
                    f"{MCP_GATEWAY_URL}/api/mcp/call",
                    json=payload
                )
                if response.status_code == 200:
                    return response.json()
                return {"error": f"MCP error: {response.status_code}"}
        except Exception as e:
            return {"error": str(e)}

    async def _synthesize_findings(
        self,
        query: str,
        gathered: dict[str, Any],
    ) -> ResearchResult:
        """Synthesize gathered information into a coherent answer."""
        # Format gathered data for synthesis
        context_parts = []
        for source, data in gathered.items():
            if "error" not in data:
                context_parts.append(f"## From {source}:\n{json.dumps(data, indent=2)[:2000]}")

        context = "\n\n".join(context_parts) if context_parts else "No relevant information found."

        prompt = ChatPromptTemplate.from_template("""
Synthesize a comprehensive answer to the user's query using the gathered information.

Query: {query}

Gathered Information:
{context}

Provide:
1. A clear, comprehensive answer
2. Key findings as bullet points
3. Sources used
4. Confidence level (high if multiple sources agree, medium if limited data, low if uncertain)
""")
        
        llm = self._create_llm(temperature=0.3, structured_output=ResearchResult)
        chain = prompt | llm
        return await chain.ainvoke({"query": query, "context": context})

    # ==================== ANALYTICS MODE ====================

    async def _execute_analytics(
        self,
        query: str,
        input_data: dict,
        result: AgentResult,
    ) -> AgentResult:
        """Execute analytics query against database."""
        database_url = input_data.get("database_url") or os.getenv("DATABASE_URL")
        
        if not database_url:
            result.error = "No database_url provided for analytics mode"
            return result

        # Generate SQL from natural language
        sql = await self._generate_sql(query, database_url)
        
        # Execute query
        data = await self._execute_sql(sql, database_url)
        
        # Generate insights
        analytics_result = await self._generate_insights(query, sql, data)

        result.success = True
        result.data = {
            "summary": analytics_result.summary,
            "data": analytics_result.data,
            "insights": analytics_result.insights,
            "query_used": analytics_result.query_used,
        }
        return result

    async def _generate_sql(self, query: str, database_url: str) -> str:
        """Generate SQL from natural language query."""
        # Get schema info for context
        schema_info = await self._get_schema_info(database_url)
        
        prompt = ChatPromptTemplate.from_template("""
Convert this natural language query to SQL.

Query: {query}

Database Schema:
{schema}

Generate a safe, read-only SQL query. Use SELECT only.
Return ONLY the SQL query, no explanation.
""")
        
        llm = self._create_llm(temperature=0.0)
        from langchain_core.output_parsers import StrOutputParser
        chain = prompt | llm | StrOutputParser()
        
        sql = await chain.ainvoke({"query": query, "schema": schema_info})
        return sql.strip().strip("```sql").strip("```").strip()

    async def _get_schema_info(self, database_url: str) -> str:
        """Get database schema information."""
        # Try MCP database server first
        try:
            result = await self._query_mcp("database-mcp", "get_schema", {}, None)
            if "error" not in result:
                return json.dumps(result, indent=2)[:3000]
        except:
            pass
        
        return "Schema not available - generate a reasonable query"

    async def _execute_sql(self, sql: str, database_url: str) -> list[dict]:
        """Execute SQL query safely."""
        try:
            result = await self._query_mcp(
                "database-mcp", "query",
                {"sql": sql}, None
            )
            if "result" in result:
                return result["result"]
            return []
        except Exception as e:
            logger.error(f"SQL execution failed: {e}")
            return []

    async def _generate_insights(
        self,
        query: str,
        sql: str,
        data: list[dict],
    ) -> AnalyticsResult:
        """Generate insights from query results."""
        prompt = ChatPromptTemplate.from_template("""
Analyze these query results and provide insights.

Original Question: {query}
SQL Query: {sql}
Results: {data}

Provide:
1. A summary of findings
2. Key insights and patterns
3. Any notable trends or anomalies
""")
        
        llm = self._create_llm(temperature=0.3, structured_output=AnalyticsResult)
        chain = prompt | llm
        
        result = await chain.ainvoke({
            "query": query,
            "sql": sql,
            "data": json.dumps(data[:100], indent=2),  # Limit data size
        })
        result.query_used = sql
        result.data = data[:100]
        return result


# ==================== BACKWARD COMPATIBILITY ====================

class ResearchAgent(UnifiedResearchAgent):
    """Backward compatible wrapper for research mode."""
    
    def __init__(
        self,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
        enable_memory: bool = True,
        document_id: Optional[str] = None,
        agent_id: Optional[str] = None,
    ):
        super().__init__(ResearchConfig(mode="research"))
        self._session_id = session_id
        self._user_id = user_id
        self._document_id = document_id
        self._agent_id = agent_id

    async def execute(self, input_data: Any, context: Optional[AgentContext] = None) -> AgentResult:
        # Inject stored context
        if self._session_id and "session_id" not in input_data:
            input_data["session_id"] = self._session_id
        if self._user_id and "user_id" not in input_data:
            input_data["user_id"] = self._user_id
        input_data["mode"] = "research"
        return await super().execute(input_data, context)


class AnalyticsAgent(UnifiedResearchAgent):
    """Backward compatible wrapper for analytics mode."""
    
    def __init__(self):
        super().__init__(ResearchConfig(mode="analytics"))

    async def execute(self, input_data: Any, context: Optional[AgentContext] = None) -> AgentResult:
        input_data["mode"] = "analytics"
        return await super().execute(input_data, context)

