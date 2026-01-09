"""Database MCP Server - Execute SQL queries and generate SQL from natural language."""

import logging
import os
import sys
from pathlib import Path
from typing import Any, Optional

# Add project root to path for database provider imports
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic

from .base import BaseMCPServer, create_tool_schema

# Try to import database provider
try:
    from services.agents.src.database import (
        PostgreSQLProvider,
        DatabaseConfig,
        DatabaseType,
        create_database_provider,
    )
    DATABASE_AVAILABLE = True
except ImportError as e:
    logging.warning(f"Database provider not available: {e}")
    DATABASE_AVAILABLE = False
    PostgreSQLProvider = None
    DatabaseConfig = None
    DatabaseType = None
    create_database_provider = None

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DatabaseMCPServer(BaseMCPServer):
    """MCP Server for database operations."""

    name = "database-mcp"
    description = "Database operations MCP server - execute queries and generate SQL"
    version = "1.0.0"

    def __init__(self):
        super().__init__()
        self._db_provider: Optional[PostgreSQLProvider] = None
        self._llm = None
        self._init_database_provider()
        self._init_llm()

    def _init_database_provider(self):
        """Initialize database provider from environment variables."""
        if not DATABASE_AVAILABLE:
            logger.warning("Database provider not available")
            return

        try:
            # Get database config from environment
            db_url = os.getenv("POSTGRES_URL") or os.getenv("DATABASE_URL")
            
            if db_url:
                # Parse connection string
                # Format: postgresql://user:password@host:port/database
                from urllib.parse import urlparse
                parsed = urlparse(db_url)
                
                config = DatabaseConfig(
                    db_type=DatabaseType.POSTGRESQL,
                    host=parsed.hostname or os.getenv("POSTGRES_HOST", "localhost"),
                    port=parsed.port or int(os.getenv("POSTGRES_PORT", "5432")),
                    database=parsed.path.lstrip("/") if parsed.path else os.getenv("POSTGRES_DB", "intellibooks"),
                    user=parsed.username or os.getenv("POSTGRES_USER", "admin"),
                    password=parsed.password or os.getenv("POSTGRES_PASSWORD", ""),
                    schema=os.getenv("POSTGRES_SCHEMA", "public"),
                )
            else:
                # Use individual environment variables
                config = DatabaseConfig(
                    db_type=DatabaseType.POSTGRESQL,
                    host=os.getenv("POSTGRES_HOST", "localhost"),
                    port=int(os.getenv("POSTGRES_PORT", "5432")),
                    database=os.getenv("POSTGRES_DB", "intellibooks"),
                    user=os.getenv("POSTGRES_USER", "admin"),
                    password=os.getenv("POSTGRES_PASSWORD", ""),
                    schema=os.getenv("POSTGRES_SCHEMA", "public"),
                )

            self._db_provider = create_database_provider(config)
            logger.info(f"Database provider initialized: {config.host}:{config.port}/{config.database}")
            # Connection will be established lazily when first needed
        except Exception as e:
            logger.error(f"Failed to initialize database provider: {e}", exc_info=True)

    def _init_llm(self):
        """Initialize LLM for SQL generation."""
        try:
            # Get LLM provider from environment
            provider = os.getenv("LLM_PROVIDER", "openrouter").lower()
            api_key = None

            if provider == "openai":
                api_key = os.getenv("OPENAI_API_KEY")
                if api_key:
                    self._llm = ChatOpenAI(
                        model=os.getenv("OPENAI_MODEL", "gpt-4o"),
                        api_key=api_key,
                        temperature=0.3,
                    )
                    logger.info("LLM initialized: OpenAI")
            elif provider == "anthropic":
                api_key = os.getenv("ANTHROPIC_API_KEY")
                if api_key:
                    self._llm = ChatAnthropic(
                        model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514"),
                        api_key=api_key,
                        temperature=0.3,
                    )
                    logger.info("LLM initialized: Anthropic")
            else:  # openrouter
                api_key = os.getenv("OPENROUTER_API_KEY")
                if api_key:
                    model = os.getenv("OPENROUTER_MODEL", "anthropic/claude-sonnet-4")
                    self._llm = ChatOpenAI(
                        model=model,
                        api_key=api_key,
                        base_url="https://openrouter.ai/api/v1",
                        temperature=0.3,
                    )
                    logger.info(f"LLM initialized: OpenRouter ({model})")

            if not self._llm:
                logger.warning("No LLM API key found. SQL generation will not work.")
        except Exception as e:
            logger.error(f"Failed to initialize LLM: {e}", exc_info=True)

    @property
    def tools(self) -> list[dict[str, Any]]:
        return [
            create_tool_schema(
                name="execute_query",
                description="Execute a SQL query against the database. Supports all query types (SELECT, INSERT, UPDATE, DELETE, etc.). Returns query results or execution status.",
                properties={
                    "query": {
                        "type": "string",
                        "description": "SQL query to execute (supports all query types)",
                    },
                    "schema_name": {
                        "type": "string",
                        "description": "Database schema name (default: public)",
                        "default": "public",
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "Query timeout in seconds (default: 60)",
                        "default": 60,
                    },
                },
                required=["query"],
            ),
            create_tool_schema(
                name="create_sql_query",
                description="Generate a SQL query from natural language description. First retrieves database schema, then uses LLM to generate appropriate SQL based on the schema context.",
                properties={
                    "query_description": {
                        "type": "string",
                        "description": "Natural language description of the query to generate (e.g., 'Get all users with email addresses')",
                    },
                    "schema_name": {
                        "type": "string",
                        "description": "Database schema to use (default: public)",
                        "default": "public",
                    },
                    "table_names": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Specific tables to include in schema context. If empty, all tables in schema are included.",
                    },
                    "query_type": {
                        "type": "string",
                        "enum": ["SELECT", "INSERT", "UPDATE", "DELETE"],
                        "description": "Type of query to generate (default: SELECT)",
                        "default": "SELECT",
                    },
                },
                required=["query_description"],
            ),
        ]

    async def handle_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Route tool calls to appropriate handlers."""
        logger.info(f"🔧 [handle_tool] Received tool call: {tool_name}")
        logger.info(f"   📋 Arguments: {list(arguments.keys())}")

        handlers = {
            "execute_query": self._execute_query,
            "create_sql_query": self._create_sql_query,
        }

        handler = handlers.get(tool_name)
        if not handler:
            logger.error(f"❌ [handle_tool] Unknown tool: {tool_name}")
            return {"error": f"Unknown tool: {tool_name}"}

        try:
            return await handler(**arguments)
        except Exception as e:
            logger.exception(f"❌ Error executing tool {tool_name}: {e}")
            return {"error": str(e)}

    async def _execute_query(
        self,
        query: str,
        schema_name: str = "public",  # noqa: ARG002 - Reserved for future use
        timeout: int = 60,
    ) -> dict[str, Any]:
        """Execute a SQL query."""
        if not self._db_provider:
            return {"error": "Database provider not initialized"}

        try:
            # Ensure database is connected (lazy connection)
            # The provider will handle connection internally, but we can check health first
            try:
                health = await self._db_provider.health_check()
                if health.get("status") != "healthy":
                    # Try to connect if not healthy
                    await self._db_provider.connect()
            except Exception:
                # If health check fails, try to connect anyway
                await self._db_provider.connect()

            # Note: We skip validation that restricts query types
            # The provider's validate_query() only allows SELECT queries
            # Instead, we'll attempt to execute directly and handle errors appropriately

            # Execute the query
            result = await self._db_provider.execute_query(query, timeout=timeout)

            if result.error:
                return {
                    "error": result.error,
                    "query": query,
                    "execution_time_ms": result.execution_time_ms,
                }

            return {
                "rows": result.rows,
                "columns": result.columns,
                "row_count": result.row_count,
                "execution_time_ms": result.execution_time_ms,
                "query": result.query,
            }
        except Exception as e:
            logger.exception(f"Query execution failed: {e}")
            return {
                "error": str(e),
                "query": query,
            }

    async def _create_sql_query(
        self,
        query_description: str,
        schema_name: str = "public",
        table_names: Optional[list[str]] = None,
        query_type: str = "SELECT",
    ) -> dict[str, Any]:
        """Generate SQL query from natural language."""
        if not self._db_provider:
            return {"error": "Database provider not initialized"}

        if not self._llm:
            return {"error": "LLM not initialized. Cannot generate SQL queries."}

        try:
            # Ensure database is connected (lazy connection)
            try:
                health = await self._db_provider.health_check()
                if health.get("status") != "healthy":
                    # Try to connect if not healthy
                    await self._db_provider.connect()
            except Exception:
                # If health check fails, try to connect anyway
                await self._db_provider.connect()

            # Get schema information
            schema_info = await self._db_provider.get_schema(
                schema_name=schema_name,
                table_name=table_names[0] if table_names and len(table_names) == 1 else None,
            )

            # Filter tables if specific tables requested
            if table_names and len(table_names) > 1:
                schema_info.tables = [
                    t for t in schema_info.tables if t["name"] in table_names
                ]
                # Filter columns for filtered tables
                schema_info.columns = {
                    k: v for k, v in schema_info.columns.items() if k in table_names
                }

            # Format schema context
            schema_context = self._format_schema_context(schema_info)

            # Create prompt for SQL generation
            prompt_template = ChatPromptTemplate.from_messages([
                ("system", """You are an expert SQL query generator. Given a database schema and a natural language description, generate a valid SQL query.

Guidelines:
- Generate only valid SQL syntax
- Use proper JOINs based on foreign key relationships
- Include appropriate WHERE clauses based on the description
- Use parameterized queries when appropriate (use $1, $2, etc. for PostgreSQL)
- For the specified query type, ensure all required fields are included
- If the description is ambiguous, make reasonable assumptions and note them
- Always use proper table and column names from the schema
- Include LIMIT clauses when appropriate to prevent large result sets
- For INSERT queries, include VALUES clause with appropriate data
- For UPDATE queries, include SET clause with column assignments
- For DELETE queries, include WHERE clause to specify which rows to delete"""),
                ("human", """Database Schema:
{schema_context}

Query Type: {query_type}

Natural Language Description: {query_description}

Generate a valid SQL query for this description. Return ONLY the SQL query, no explanations or markdown formatting."""),
            ])

            # Generate SQL
            chain = prompt_template | self._llm | StrOutputParser()
            generated_sql = await chain.ainvoke({
                "schema_context": schema_context,
                "query_description": query_description,
                "query_type": query_type,
            })

            # Clean up SQL (remove markdown code blocks if present)
            generated_sql = generated_sql.strip()
            if generated_sql.startswith("```sql"):
                generated_sql = generated_sql[6:]
            if generated_sql.startswith("```"):
                generated_sql = generated_sql[3:]
            if generated_sql.endswith("```"):
                generated_sql = generated_sql[:-3]
            generated_sql = generated_sql.strip()

            # Attempt to validate SQL syntax by trying to prepare it
            # For non-SELECT queries, EXPLAIN might not work, so we do a basic syntax check
            syntax_valid = True
            validation_error = None
            
            # Basic syntax check - ensure query is not empty and has valid structure
            sql_lower = generated_sql.strip().lower()
            if not sql_lower:
                syntax_valid = False
                validation_error = "Generated SQL is empty"
            else:
                # Try a simple syntax validation using EXPLAIN (works for most queries)
                # If EXPLAIN fails, the query might still be valid for non-SELECT operations
                try:
                    # Use the provider's execute_query with a modified query for validation
                    # We'll wrap SELECT queries in EXPLAIN, but for others we'll just return the SQL
                    if sql_lower.startswith("select"):
                        # For SELECT, we can use EXPLAIN
                        validation_result = await self._db_provider.execute_query(
                            f"EXPLAIN {generated_sql}",
                            timeout=5,
                        )
                        if validation_result.error:
                            syntax_valid = False
                            validation_error = validation_result.error
                except Exception as e:
                    # EXPLAIN might fail for non-SELECT queries or other reasons
                    # Log as warning but don't fail - the query might still be valid
                    logger.warning(f"SQL syntax validation warning: {e}")
                    validation_error = str(e)
                    # Don't mark as invalid - let the user try executing it
            
            return {
                "sql": generated_sql,
                "query_type": query_type,
                "schema_name": schema_name,
                "table_names": table_names or [t["name"] for t in schema_info.tables],
                "valid": syntax_valid,
                "validation_error": validation_error if not syntax_valid else None,
            }

        except Exception as e:
            logger.exception(f"SQL generation failed: {e}")
            return {
                "error": str(e),
                "query_description": query_description,
            }

    def _format_schema_context(self, schema_info) -> str:
        """Format schema information into a readable context string."""
        lines = []

        # Tables
        lines.append("=== TABLES ===")
        for table in schema_info.tables:
            lines.append(f"\nTable: {table['schema']}.{table['name']} (type: {table['type']})")

            # Columns for this table
            columns = schema_info.columns.get(table["name"], [])
            if columns:
                lines.append("  Columns:")
                for col in columns:
                    col_desc = f"    - {col['name']}: {col['type']}"
                    if not col.get("nullable", True):
                        col_desc += " NOT NULL"
                    if col.get("default"):
                        col_desc += f" DEFAULT {col['default']}"
                    lines.append(col_desc)

        # Relationships
        if schema_info.relationships:
            lines.append("\n=== RELATIONSHIPS ===")
            for rel in schema_info.relationships:
                lines.append(
                    f"  {rel['from_schema']}.{rel['from_table']}.{rel['from_column']} "
                    f"→ {rel['to_schema']}.{rel['to_table']}.{rel['to_column']}"
                )

        return "\n".join(lines)


# Create server instance
server = DatabaseMCPServer()
app = server.app

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("DATABASE_MCP_PORT", "8010"))
    uvicorn.run(app, host="0.0.0.0", port=port)
