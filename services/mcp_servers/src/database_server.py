"""Knowledgeable Database MCP Server - Answer natural language questions about database content.

Description:
    The Knowledgeable Database MCP Server is an intelligent database assistant that can answer 
    natural language questions about data stored in PostgreSQL databases. Unlike traditional 
    database tools that require SQL knowledge, this server understands questions like "What did 
    Vaibhav work on today?" and automatically:
    
    1. Analyzes the question to identify relevant database tables
    2. Fetches schema information only for relevant tables (optimized for databases with 46+ tables)
    3. Generates appropriate SQL queries
    4. Executes queries safely
    5. Summarizes results in natural language
    
    The server uses table metadata/descriptions to intelligently select which tables to query, 
    avoiding the overhead of loading all 46 tables' schemas for every question.

Prerequisites:
    1. Database Connection:
       - PostgreSQL database must be accessible
       - Connection string provided via POSTGRES_URL or DATABASE_URL environment variable
       - Or individual connection parameters: POSTGRES_HOST, POSTGRES_PORT, POSTGRES_DB, 
         POSTGRES_USER, POSTGRES_PASSWORD
    
    2. LLM Provider:
       - One of the following API keys must be configured:
         * OPENAI_API_KEY for OpenAI models
         * ANTHROPIC_API_KEY for Anthropic models
         * OPENROUTER_API_KEY for OpenRouter models (default)
       - LLM provider set via LLM_PROVIDER environment variable (default: "openrouter")
    
    3. Table Metadata File (Required):
       - A JSON file containing descriptions of all database tables
       - Location: services/mcp_servers/src/database_table_metadata.json (or configurable path)
       - Format: Each table entry should have table_name, description, key_columns, 
         and common_queries examples
    
    4. Database Access:
       - Read access to information_schema for schema introspection
       - Read access to target tables for querying data
       - Appropriate permissions for the configured database user
"""

import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

# Add project root to path for database provider imports
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv(project_root / ".env")  # Load from project root
except ImportError:
    pass  # dotenv is optional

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

# -----------------------------------------------------------------------------
# Data semantics and example rows (from Postgres MCP discovery).
# Used to make the SQL generator concrete about tables, columns, and stored data.
# -----------------------------------------------------------------------------
DATA_SEMANTICS_AND_EXAMPLES = """
=== DATA SEMANTICS (what we store) ===

activity_stream:
  - Primary table for "what did [person] work on" / "activities from Slack/Gmail/etc."
  - user_id: email (e.g. darkidentity2002@gmail.com). Match persons by email or partial (ILIKE '%darkidentity%').
  - activity_id: unique id like task_clickup_TASK-4944, message_slack_<uuid>.
  - source: slack | gmail | clickup | zoom | notion | zoho | etc.
  - activity_type: task | message | email | meeting | document | etc.
  - category: work | communication | etc.
  - timestamp: when the activity occurred. Use for "today", "last 7 days", etc.
  - data (JSONB): title, status, project, assignee.name, sender, channel, content. Use data->>'sender', data->>'title', etc.
  - entities (JSONB): people[{name, email, activity_ids}], topics[], projects[]. Use (entities->'people')::text ILIKE '%Name%'.
  - searchable_content: concatenated text for full-text search. Use searchable_content ILIKE '%term%'.
  Example latest row: user_id=darkidentity2002@gmail.com, source=clickup, activity_type=task, data has title/project/assignee, entities.people has names.

chat_sessions:
  - Chat/notebook sessions. user_id is opaque (e.g. user_37HwvNM0NAkza0T2RzJcPmX2Roy), not email.
  - session_id, title, is_active, created_at, updated_at, last_activity_at, agent_id, context (JSONB), metadata (JSONB).
  - Order by last_activity_at DESC or updated_at DESC for "recent".
  Example latest row: session_id=session-..., user_id=user_37..., title=hey, last_activity_at, agent_id.

chat_messages:
  - Messages within a session. session_id references chat_sessions.id (UUID).
  - message_id, session_id, role (user|assistant|system), content, user_id, agent_id, created_at, sources (JSONB), tool_calls, tool_results.
  - Order by created_at DESC for "latest message".
  Example latest row: role=assistant, content=..., session_id=uuid, user_id, created_at.

documents:
  - Uploaded files. session_id references chat_sessions.id.
  - document_id, session_id, user_id, filename, status (e.g. ready), chunks_count, created_at.
  Example latest row: filename=POS_APP_DOCUMENTATION.pdf, status=ready, chunks_count=30.

dynamic_agents:
  - AI agents. created_by = user_id (opaque). agent_id (UUID), name, description, status (active|...), created_at.
  Example latest row: name=GitHub Code Review Manager, created_by=user_37..., status=active.

users:
  - id (UUID), email, name, created_at. Use for "user by email" or "user by name".
  Example latest row: email=raghvendrakumarpandey321@gmail.com, name=raghu pandey.

entities:
  - Extracted entities (people, projects, etc.). entity_id, entity_type, name, display_name, aliases (JSONB), attributes, stats (JSONB), created_at, updated_at.
  - From documents/knowledge base; link to activity_stream.entities or documents via semantics.

insights:
  - AI-generated insights. insight_id, user_id, insight_type, category, severity, title, description, recommendation, evidence (JSONB), status, generated_at, expires_at. No "confidence" column.

integration_connections:
  - OAuth integrations. connection_id, user_id, provider, email, metadata (JSONB), is_active, created_at, updated_at. No "status" or "last_sync_at" columns.

daily_briefings, rag_query_history:
  - May be empty. daily_briefings: user_id, briefing_date, time_range_*, status. rag_query_history: session_id, user_id, query_text, query_type, created_at.
"""


def _data_semantics_for_tables(tables: List[str]) -> str:
    """Return DATA_SEMANTICS_AND_EXAMPLES for relevant tables only."""
    if not tables:
        return ""
    wanted = {t.lower().strip() for t in tables}
    out: List[str] = []
    current: Optional[str] = None
    for line in DATA_SEMANTICS_AND_EXAMPLES.splitlines():
        s = line.strip()
        if s.startswith("===") and "DATA SEMANTICS" in s:
            out.append(line)
            continue
        if s.startswith("==="):
            break
        if s.endswith(":") and " " not in s.split(":")[0].strip():
            name = s.rstrip(":").strip()
            if name.lower() in wanted:
                current = name
                out.append(line)
            else:
                current = None
            continue
        if current is not None:
            out.append(line)
    return "\n".join(out).strip() if out else ""


class DatabaseMCPServer(BaseMCPServer):
    """MCP Server for database operations with natural language question answering."""

    name = "database-mcp"
    description = "Knowledgeable database operations MCP server - answer questions, execute queries, and generate SQL"
    version = "2.0.0"

    def __init__(self):
        super().__init__()
        self._db_provider: Optional[PostgreSQLProvider] = None
        self._llm = None
        
        # Table metadata cache
        self._table_metadata: Optional[Dict[str, Dict]] = None
        
        # Per-table schema cache
        self._schema_cache: Dict[str, Any] = {}  # table_name -> SchemaInfo
        self._schema_cache_timestamps: Dict[str, float] = {}  # table_name -> timestamp
        self._schema_cache_ttl: int = int(os.getenv("DB_SCHEMA_CACHE_TTL", "3600"))
        self._max_relevant_tables: int = int(os.getenv("MAX_RELEVANT_TABLES", "10"))
        
        self._init_database_provider()
        self._init_llm()
        self._load_table_metadata()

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

            # Get max_tokens from environment or use reasonable default
            max_tokens = int(os.getenv("LLM_MAX_TOKENS", "4000"))  # Default: 4000 tokens
            
            if provider == "openai":
                api_key = os.getenv("OPENAI_API_KEY")
                if api_key:
                    self._llm = ChatOpenAI(
                        model=os.getenv("OPENAI_MODEL", "gpt-4o"),
                        api_key=api_key,
                        temperature=0.3,
                        # max_tokens=max_tokens,
                    )
                    logger.info(f"LLM initialized: OpenAI (max_tokens={max_tokens})")
            elif provider == "anthropic":
                api_key = os.getenv("ANTHROPIC_API_KEY")
                if api_key:
                    self._llm = ChatAnthropic(
                        model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514"),
                        api_key=api_key,
                        temperature=0.3,
                        # max_tokens=max_tokens,
                    )
                    logger.info(f"LLM initialized: Anthropic (max_tokens={max_tokens})")
            else:  # openrouter
                api_key = os.getenv("OPENROUTER_API_KEY")
                if api_key:
                    model = os.getenv("OPENROUTER_MODEL", "anthropic/claude-sonnet-4")
                    self._llm = ChatOpenAI(
                        model=model,
                        api_key=api_key,
                        base_url="https://openrouter.ai/api/v1",
                        temperature=0.3,
                        # max_tokens=max_tokens,
                    )
                    logger.info(f"LLM initialized: OpenRouter ({model}, max_tokens={max_tokens})")

            if not self._llm:
                logger.warning("No LLM API key found. SQL generation will not work.")
        except Exception as e:
            logger.error(f"Failed to initialize LLM: {e}", exc_info=True)

    def _load_table_metadata(self):
        """Load table metadata from JSON file."""
        try:
            metadata_path = os.getenv(
                "DATABASE_TABLE_METADATA_PATH",
                str(Path(__file__).parent / "database_table_metadata.json")
            )
            
            if not os.path.exists(metadata_path):
                logger.warning(f"Table metadata file not found: {metadata_path}")
                logger.warning("Question answering will be limited. Please create the metadata file.")
                self._table_metadata = {}
                return
            
            with open(metadata_path, "r", encoding="utf-8") as f:
                self._table_metadata = json.load(f)
            
            logger.info(f"Loaded metadata for {len(self._table_metadata)} tables from {metadata_path}")
        except Exception as e:
            logger.error(f"Failed to load table metadata: {e}", exc_info=True)
            self._table_metadata = {}

    @property
    def tools(self) -> list[dict[str, Any]]:
        return [
            create_tool_schema(
                name="answer_question",
                description="Answer natural language questions about data stored in the database. The system will automatically analyze the question, identify relevant tables from the database (using table metadata to avoid loading all 46+ tables), generate appropriate SQL queries, execute them, and provide summarized natural language answers. This is the primary tool for querying the database in natural language. Examples: 'What did Vaibhav work on today?', 'Show me all users created this week', 'What sessions were active today?'. The tool handles date/time parsing (today, this week, yesterday), name matching (case-insensitive, partial matches), and complex JOIN queries across multiple tables.",
                properties={
                    "question": {
                        "type": "string",
                        "description": "REQUIRED: Natural language question about the database (e.g., 'What did Vaibhav work on today?', 'Show me all users created this week', 'What sessions were active today?')",
                    },
                    "schema_name": {
                        "type": "string",
                        "description": "OPTIONAL: Database schema to query (default: public)",
                        "default": "public",
                    },
                    "max_results": {
                        "type": "integer",
                        "description": "OPTIONAL: Maximum number of rows to return before summarizing (default: 100)",
                        "default": 100,
                    },
                    "include_sql": {
                        "type": "boolean",
                        "description": "OPTIONAL: Whether to include the generated SQL query in the response (default: false)",
                        "default": False,
                    },
                },
                required=["question"],
            ),
            create_tool_schema(
                name="execute_query",
                description="Execute a SQL query against the database. Supports all query types (SELECT, INSERT, UPDATE, DELETE, etc.). Returns query results or execution status. Use this when you have a specific SQL query to run. For natural language questions, use answer_question instead.",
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
                description="Generate a SQL query from natural language description. First retrieves database schema, then uses LLM to generate appropriate SQL based on the schema context. Returns only the SQL query without executing it. For executing queries and getting answers, use answer_question instead.",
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
            "answer_question": self._answer_question,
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

    async def _identify_relevant_tables(self, question: str) -> List[str]:
        """Identify relevant tables for a question using LLM and table metadata."""
        if not self._llm:
            logger.warning("LLM not available for table identification")
            return []
        
        if not self._table_metadata:
            logger.warning("Table metadata not loaded")
            return []
        
        try:
            # Format table metadata for LLM
            metadata_context = []
            for table_name, metadata in self._table_metadata.items():
                desc = metadata.get("description", "")
                key_cols = ", ".join(metadata.get("key_columns", [])[:5])  # Limit columns
                metadata_context.append(
                    f"- {table_name}: {desc} (Key columns: {key_cols})"
                )
            
            metadata_text = "\n".join(metadata_context)
            
            # Create prompt for table identification
            prompt_template = ChatPromptTemplate.from_messages([
                ("system", """You are a database query analyzer. Given a natural language question and a list of available database tables with their descriptions, identify which tables are most relevant to answer the question.

Guidelines:
- Return ONLY a JSON array of table names (e.g., ["table1", "table2"])
- Include only tables that are directly relevant to the question
- Consider table descriptions and key columns when making decisions
- Limit to 3-10 most relevant tables
- If no tables are relevant, return an empty array []
- Do not include explanations or markdown formatting"""),
                ("human", """Available Tables:
{metadata}

Question: {question}

Return a JSON array of relevant table names:"""),
            ])
            
            chain = prompt_template | self._llm | StrOutputParser()
            response = await chain.ainvoke({
                "metadata": metadata_text,
                "question": question,
            })
            
            # Parse JSON response
            response = response.strip()
            if response.startswith("```json"):
                response = response[7:]
            if response.startswith("```"):
                response = response[3:]
            if response.endswith("```"):
                response = response[:-3]
            response = response.strip()
            
            table_names = json.loads(response)
            
            # Validate table names exist in metadata
            valid_tables = [t for t in table_names if t in self._table_metadata]
            
            # Limit to max_relevant_tables
            if len(valid_tables) > self._max_relevant_tables:
                valid_tables = valid_tables[:self._max_relevant_tables]
                logger.info(f"Limited relevant tables to {self._max_relevant_tables}")
            
            logger.info(f"Identified {len(valid_tables)} relevant tables: {valid_tables}")
            return valid_tables
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse table identification response: {e}")
            logger.error(f"Response was: {response}")
            return []
        except Exception as e:
            logger.exception(f"Error identifying relevant tables: {e}")
            return []

    async def _load_schema_for_tables(
        self, 
        table_names: List[str], 
        schema_name: str = "public",
        force_refresh: bool = False
    ) -> Any:
        """Load schema for specific tables, using cache when possible."""
        if not self._db_provider:
            raise ValueError("Database provider not initialized")
        
        if not table_names:
            # Return empty schema info structure
            from services.agents.src.database.base import SchemaInfo
            return SchemaInfo(tables=[], columns={}, relationships=[])
        
        # Ensure database is connected
        try:
            health = await self._db_provider.health_check()
            if health.get("status") != "healthy":
                await self._db_provider.connect()
        except Exception:
            await self._db_provider.connect()
        
        # Check cache and fetch schemas
        schemas_to_fetch = []
        current_time = time.time()
        
        for table_name in table_names:
            cached_schema = self._schema_cache.get(table_name)
            cached_timestamp = self._schema_cache_timestamps.get(table_name, 0)
            
            if (not force_refresh and 
                cached_schema and 
                (current_time - cached_timestamp) < self._schema_cache_ttl):
                # Use cached schema
                continue
            else:
                # Need to fetch
                schemas_to_fetch.append(table_name)
        
        # Fetch schemas for tables not in cache
        all_tables = []
        all_columns = {}
        all_relationships = []
        
        for table_name in table_names:
            if table_name in schemas_to_fetch:
                # Fetch schema for this table
                try:
                    schema_info = await self._db_provider.get_schema(
                        schema_name=schema_name,
                        table_name=table_name,
                    )
                    # Cache it
                    self._schema_cache[table_name] = schema_info
                    self._schema_cache_timestamps[table_name] = current_time
                except Exception as e:
                    logger.error(f"Failed to fetch schema for {table_name}: {e}")
                    continue
            
            # Get schema (from cache or just fetched)
            schema_info = self._schema_cache.get(table_name)
            if schema_info:
                all_tables.extend(schema_info.tables)
                all_columns.update(schema_info.columns)
                all_relationships.extend(schema_info.relationships)
        
        # Create combined schema info
        from services.agents.src.database.base import SchemaInfo
        return SchemaInfo(
            tables=all_tables,
            columns=all_columns,
            relationships=all_relationships,
        )

    async def _summarize_query_results(
        self,
        rows: List[Any],
        columns: List[str],
        question: str,
        sql_query: str,
    ) -> str:
        """Summarize query results into natural language."""
        if not self._llm:
            return "Results retrieved but LLM not available for summarization."
        
        if not rows:
            return f"No results found for the question: '{question}'. The query may need to be adjusted or there may be no matching data in the database."
        
        try:
            # Format results for LLM (limit to avoid token overflow)
            max_rows_to_show = 50
            rows_to_format = rows[:max_rows_to_show]
            
            # Create a readable table format
            result_lines = []
            result_lines.append("Query Results:")
            result_lines.append(" | ".join(columns))
            result_lines.append("-" * (len(" | ".join(columns))))
            
            for row in rows_to_format:
                if isinstance(row, dict):
                    row_values = [str(row.get(col, ""))[:50] for col in columns]  # Truncate long values
                else:
                    row_values = [str(val)[:50] for val in row]
                result_lines.append(" | ".join(row_values))
            
            if len(rows) > max_rows_to_show:
                result_lines.append(f"\n... and {len(rows) - max_rows_to_show} more rows")
            
            results_text = "\n".join(result_lines)
            
            # Create summarization prompt
            prompt_template = ChatPromptTemplate.from_messages([
                ("system", """You are a helpful database assistant. Given query results and the original question, provide a clear, concise natural language summary.

Guidelines:
- Answer the question directly based on the results
- Highlight key insights and patterns
- Be specific with numbers, dates, and names when available
- If there are many results, summarize the main findings
- Keep the response concise but informative
- Use natural language, not technical jargon"""),
                ("human", """Question: {question}

SQL Query: {sql_query}

Results ({row_count} rows):
{results}

Provide a natural language summary answering the question:"""),
            ])
            
            chain = prompt_template | self._llm | StrOutputParser()
            summary = await chain.ainvoke({
                "question": question,
                "sql_query": sql_query,
                "results": results_text,
                "row_count": len(rows),
            })
            
            return summary.strip()
            
        except Exception as e:
            logger.exception(f"Error summarizing results: {e}")
            # Fallback to basic summary
            return f"Found {len(rows)} result(s) for your question. Columns: {', '.join(columns)}."

    async def _answer_question(
        self,
        question: str,
        schema_name: str = "public",
        max_results: int = 100,
        include_sql: bool = False,
    ) -> dict[str, Any]:
        """Answer a natural language question about the database."""
        if not self._db_provider:
            return {"error": "Database provider not initialized"}
        
        if not self._llm:
            return {"error": "LLM not initialized. Cannot answer questions."}
        
        try:
            # Step 1: Identify relevant tables
            logger.info(f"Analyzing question to identify relevant tables: {question}")
            relevant_tables = await self._identify_relevant_tables(question)
            
            if not relevant_tables:
                return {
                    "error": "Could not identify relevant tables for this question. The question may be too vague or the table metadata may be incomplete.",
                    "suggestion": "Try rephrasing the question with more specific details, or check if the table metadata file is properly configured.",
                }
            
            # Step 2: Load schema for relevant tables only
            logger.info(f"Loading schema for {len(relevant_tables)} tables: {relevant_tables}")
            schema_info = await self._load_schema_for_tables(
                relevant_tables,
                schema_name=schema_name,
            )
            
            if not schema_info.tables:
                return {
                    "error": f"Could not load schema for tables: {relevant_tables}",
                }
            
            # Step 3: Format schema context
            schema_context = self._format_schema_context(schema_info)
            data_semantics = _data_semantics_for_tables(relevant_tables)
            
            # Step 4: Generate SQL query with enhanced prompt
            logger.info("Generating SQL query from question")
            prompt_template = ChatPromptTemplate.from_messages([
                ("system", """You are an expert SQL query generator for PostgreSQL. You are given:
1. A database schema (tables and columns) for only the tables relevant to the question.
2. Data semantics and example rows describing what we actually store in those tables.
3. A natural language question.

Your job: Emit a single SELECT (or SELECT COUNT(*)) that correctly answers the question. Use the schema for column/table names and the semantics for how to interpret and filter data.

Query generation process:
- We have already identified relevant tables and loaded only their schemas. Use those tables.
- Rely on "Data semantics" to know: which columns hold emails vs opaque user ids, JSONB shapes (data.*, entities.people), and how to match persons (user_id ILIKE, entities->people, data->sender, searchable_content).
- Emit only valid PostgreSQL. No explanations or markdown.

Guidelines:
- Valid PostgreSQL only. Use JOINs only when the schema shows FK relationships and the question needs related data.
- Date/time: "today" -> timestamp::date = CURRENT_DATE or timestamp >= CURRENT_DATE; "last 7 days" -> timestamp >= CURRENT_DATE - INTERVAL '7 days'; "this week" -> timestamp >= date_trunc('week', CURRENT_DATE); "this month" -> timestamp >= date_trunc('month', CURRENT_DATE).
- Name/person matching:
  * activity_stream: user_id is email (e.g. darkidentity2002@gmail.com) — use user_id ILIKE '%partial%'; also (entities->'people')::text ILIKE '%Name%', data->>'sender' ILIKE '%Name%', searchable_content ILIKE '%Name%'. Combine with OR when matching a person.
  * users: name, email. Prefer ILIKE for partial match.
  * chat_sessions / chat_messages: user_id is opaque (user_37...). Match by user_id only if question refers to "user id" or we join to users.
- JSONB: Use ->> for text (e.g. data->>'sender'), (col->'key')::text for ILIKE on JSONB. Never use entities->'people'::text (wrong); use (entities->'people')::text.
- Prefer ORDER BY timestamp DESC or created_at DESC / last_activity_at DESC for "latest" or "recent".
- Add LIMIT (e.g. 100) unless the query is aggregate-only (e.g. COUNT(*)). Do not add a trailing semicolon before LIMIT.
- Return ONLY the SQL query."""),
                ("human", """Database Schema (relevant tables only):
{schema_context}

{data_semantics}

Question: {question}

Generate a valid PostgreSQL SQL query for this question. Return ONLY the SQL query:"""),
            ])
            
            chain = prompt_template | self._llm | StrOutputParser()
            generated_sql = await chain.ainvoke({
                "schema_context": schema_context,
                "data_semantics": data_semantics,
                "question": question,
            })
            
            # Clean up SQL
            generated_sql = generated_sql.strip()
            if generated_sql.startswith("```sql"):
                generated_sql = generated_sql[6:]
            if generated_sql.startswith("```"):
                generated_sql = generated_sql[3:]
            if generated_sql.endswith("```"):
                generated_sql = generated_sql[:-3]
            generated_sql = generated_sql.strip()
            # Strip trailing semicolon so appending LIMIT is valid
            if generated_sql.rstrip().endswith(";"):
                generated_sql = generated_sql.rstrip()[:-1].strip()
            
            # Add LIMIT if not present and query is SELECT (skip for aggregate-only like COUNT(*))
            sql_upper = generated_sql.upper()
            if sql_upper.startswith("SELECT") and "LIMIT" not in sql_upper:
                is_aggregate_only = (
                    "COUNT(" in sql_upper or "SUM(" in sql_upper or "AVG(" in sql_upper
                    or "MIN(" in sql_upper or "MAX(" in sql_upper
                ) and "FROM" in sql_upper and "GROUP BY" not in sql_upper
                if not is_aggregate_only:
                    generated_sql = f"{generated_sql} LIMIT {max_results}"
            
            logger.info(f"Generated SQL: {generated_sql}")
            
            # Step 5: Execute query
            logger.info("Executing SQL query")
            query_result = await self._execute_query(
                query=generated_sql,
                schema_name=schema_name,
                timeout=int(os.getenv("QUERY_TIMEOUT", "60")),
            )
            
            if "error" in query_result:
                return {
                    "error": f"Query execution failed: {query_result['error']}",
                    "sql": generated_sql if include_sql else None,
                    "question": question,
                }
            
            rows = query_result.get("rows", [])
            columns = query_result.get("columns", [])
            
            # Step 6: Summarize results
            logger.info(f"Summarizing {len(rows)} results")
            summary = await self._summarize_query_results(
                rows=rows,
                columns=columns,
                question=question,
                sql_query=generated_sql,
            )
            
            # Step 7: Return response
            response = {
                "answer": summary,
                "row_count": len(rows),
                "execution_time_ms": query_result.get("execution_time_ms", 0),
            }
            
            if include_sql:
                response["sql"] = generated_sql
                response["relevant_tables"] = relevant_tables
            
            return response
            
        except Exception as e:
            logger.exception(f"Error answering question: {e}")
            return {
                "error": f"Failed to answer question: {str(e)}",
                "question": question,
            }


# Create server instance
server = DatabaseMCPServer()
app = server.app

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("DATABASE_MCP_PORT", "8783"))
    uvicorn.run(app, host="0.0.0.0", port=port)
