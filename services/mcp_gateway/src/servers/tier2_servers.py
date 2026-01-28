"""
Tier 2 MCP Servers - Secondary Production Servers

These are important but secondary MCP servers to implement after Tier 1:
- teams-mcp: Microsoft Teams integration
- drive-mcp: Google Drive file operations
- jira-mcp: Jira issue tracking
- notion-mcp: Notion pages and databases
- azure-devops-mcp: Azure DevOps integration
- dbt-mcp: DBT data transformation integration
- airflow-mcp: Apache Airflow pipeline orchestration
"""

import os

TIER2_SERVERS = [
    # ============================================
    # Data Engineering Servers (DBT, Airflow)
    # ============================================
    {
        "name": "dbt-mcp",
        "version": "1.0.0",
        "description": "DBT (Data Build Tool) integration for data transformations, model management, and version control",
        "endpoint": os.getenv("DBT_MCP_URL", "http://localhost:8031"),
        "transport": "http",
        "tools": [
            {"name": "create_dbt_project", "description": "Create a new DBT project for a migration"},
            {"name": "list_dbt_projects", "description": "List all DBT projects available"},
            {"name": "list_dbt_models", "description": "List all models in a DBT project"},
            {"name": "create_dbt_model", "description": "Create a new DBT model (SQL file)"},
            {"name": "run_dbt_model", "description": "Run DBT models"},
            {"name": "test_dbt_model", "description": "Run DBT tests on models"},
            {"name": "compile_dbt", "description": "Compile DBT models without execution"},
            {"name": "generate_dbt_docs", "description": "Generate DBT documentation"},
            {"name": "get_dbt_model_lineage", "description": "Get model dependencies/lineage"},
            {"name": "get_dbt_run_results", "description": "Get last DBT run results"},
            {"name": "validate_dbt_project", "description": "Validate DBT project configuration"},
        ],
        "metadata": {
            "category": "data-engineering",
            "requires_auth": False,
            "tier": 2,
            "critical": True,
            "description": "Critical for data transformation workflows"
        },
    },
    {
        "name": "airflow-mcp",
        "version": "1.0.0",
        "description": "Apache Airflow integration for pipeline orchestration, DAG management, and monitoring",
        "endpoint": os.getenv("AIRFLOW_MCP_URL", "http://localhost:8032"),
        "transport": "http",
        "tools": [
            {"name": "list_dags", "description": "List all available DAGs"},
            {"name": "get_dag", "description": "Get details of a specific DAG"},
            {"name": "trigger_dag", "description": "Trigger a DAG run with configuration"},
            {"name": "get_dag_run", "description": "Get status of a DAG run"},
            {"name": "list_dag_runs", "description": "List DAG runs for a specific DAG"},
            {"name": "get_task_instances", "description": "Get task instances for a DAG run"},
            {"name": "get_task_logs", "description": "Get logs for a task instance"},
            {"name": "pause_dag", "description": "Pause a DAG"},
            {"name": "unpause_dag", "description": "Unpause a DAG"},
            {"name": "clear_dag_run", "description": "Clear a DAG run for re-execution"},
            {"name": "get_dag_source", "description": "Get DAG source code"},
            {"name": "set_dag_run_note", "description": "Set a note on a DAG run"},
            {"name": "get_import_errors", "description": "Get DAG import errors"},
            {"name": "get_health", "description": "Get Airflow health status"},
            {"name": "set_variable", "description": "Set an Airflow variable"},
            {"name": "get_variable", "description": "Get an Airflow variable"},
        ],
        "metadata": {
            "category": "data-engineering",
            "requires_auth": False,
            "tier": 2,
            "critical": True,
            "description": "Pipeline orchestration for migration workflows"
        },
    },
    # ============================================
    # Communication Servers
    # ============================================
    {
        "name": "teams-mcp",
        "version": "1.0.0",
        "description": "Microsoft Teams integration MCP server",
        "endpoint": os.getenv("TEAMS_MCP_URL", "http://localhost:8774"),
        "transport": "http",
        "tools": [
            {"name": "send_channel_message", "description": "Send a Teams channel message"},
            {"name": "list_teams", "description": "List Teams the user belongs to"},
            {"name": "list_channels", "description": "List channels in a team"},
            {"name": "get_channel_messages", "description": "Get channel messages"},
            {"name": "send_direct_message", "description": "Send a direct message to a user"},
            {"name": "list_team_members", "description": "List members of a team"},
        ],
        "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "microsoft-teams", "tier": 2},
    },
    {
        "name": "drive-mcp",
        "version": "1.0.0",
        "description": "Google Drive integration MCP server",
        "endpoint": os.getenv("DRIVE_MCP_URL", "http://localhost:8779"),
        "transport": "http",
        "tools": [
            {"name": "list_files", "description": "List Drive files and folders"},
            {"name": "get_file", "description": "Get file metadata"},
            {"name": "download_file", "description": "Download file content"},
            {"name": "search_files", "description": "Search files by name or content"},
            {"name": "upload_file", "description": "Upload a file to Drive"},
            {"name": "create_folder", "description": "Create a new folder"},
        ],
        "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "google-drive", "tier": 2},
    },
    {
        "name": "jira-mcp",
        "version": "1.0.0",
        "description": "Jira integration MCP server via Nango OAuth",
        "endpoint": os.getenv("JIRA_MCP_URL", "http://localhost:8778"),
        "transport": "http",
        "tools": [
            {"name": "list_projects", "description": "List Jira projects"},
            {"name": "search_issues", "description": "Search issues using JQL"},
            {"name": "get_issue", "description": "Get issue details"},
            {"name": "create_issue", "description": "Create a new issue"},
            {"name": "update_issue", "description": "Update an issue"},
            {"name": "transition_issue", "description": "Transition issue status"},
            {"name": "add_comment", "description": "Add a comment to an issue"},
            {"name": "get_my_issues", "description": "Get issues assigned to current user"},
            {"name": "list_sprints", "description": "List sprints for a board"},
        ],
        "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "jira", "tier": 2},
    },
    {
        "name": "notion-mcp",
        "version": "1.0.0",
        "description": "Notion integration MCP server via Nango OAuth",
        "endpoint": os.getenv("NOTION_MCP_URL", "http://localhost:8777"),
        "transport": "http",
        "tools": [
            {"name": "search", "description": "Search Notion pages and databases"},
            {"name": "get_page", "description": "Get a Notion page"},
            {"name": "get_page_content", "description": "Get content blocks from a page"},
            {"name": "create_page", "description": "Create a new page"},
            {"name": "update_page", "description": "Update page properties"},
            {"name": "query_database", "description": "Query a Notion database"},
            {"name": "get_database", "description": "Get database schema"},
            {"name": "append_block", "description": "Append content to a page"},
            {"name": "list_users", "description": "List workspace users"},
        ],
        "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "notion", "tier": 2},
    },
    {
        "name": "azure-devops-mcp",
        "version": "1.0.0",
        "description": "Azure DevOps integration MCP server",
        "endpoint": os.getenv("AZURE_DEVOPS_MCP_URL", "http://localhost:8780"),
        "transport": "http",
        "tools": [
            {"name": "list_projects", "description": "List Azure DevOps projects"},
            {"name": "list_work_items", "description": "List work items in a project"},
            {"name": "get_work_item", "description": "Get work item details"},
            {"name": "create_work_item", "description": "Create a new work item"},
            {"name": "update_work_item", "description": "Update a work item"},
            {"name": "list_repos", "description": "List repositories in a project"},
            {"name": "list_pipelines", "description": "List build/release pipelines"},
            {"name": "trigger_pipeline", "description": "Trigger a pipeline run"},
        ],
        "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "azure-devops", "tier": 2},
    },
    # Infrastructure servers (no OAuth needed)
    {
        "name": "neo4j-mcp",
        "version": "1.0.0",
        "description": "Neo4j knowledge graph MCP server",
        "endpoint": os.getenv("NEO4J_MCP_URL", "http://localhost:8019"),
        "transport": "http",
        "tools": [
            {"name": "query_graph", "description": "Execute Cypher query"},
            {"name": "find_entities", "description": "Find entities by name"},
            {"name": "find_paths", "description": "Find paths between entities"},
            {"name": "add_entity", "description": "Add an entity to the graph"},
        ],
        "metadata": {"category": "infrastructure", "tier": 2},
    },
    {
        "name": "chromadb-mcp",
        "version": "1.0.0",
        "description": "ChromaDB vector search MCP server",
        "endpoint": os.getenv("CHROMADB_MCP_URL", "http://localhost:8020"),
        "transport": "http",
        "tools": [
            {"name": "search", "description": "Semantic vector search"},
            {"name": "add_documents", "description": "Add documents to collection"},
            {"name": "delete_documents", "description": "Delete documents"},
            {"name": "get_collection_stats", "description": "Get collection statistics"},
        ],
        "metadata": {"category": "infrastructure", "tier": 2},
    },
    {
        "name": "brave-search-mcp",
        "version": "1.0.0",
        "description": "Brave Search web search MCP server",
        "endpoint": os.getenv("BRAVE_SEARCH_MCP_URL", "http://localhost:8025"),
        "transport": "http",
        "tools": [
            {"name": "web_search", "description": "Search the web using Brave Search API"},
            {"name": "local_search", "description": "Search for local businesses and places"},
            {"name": "news_search", "description": "Search recent news articles"},
        ],
        "metadata": {"category": "search", "requires_auth": True, "tier": 2},
    },
]

