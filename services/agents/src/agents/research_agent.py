"""Research Agent - Intelligent research agent using LangChain Deep Agents with RAG."""

from typing import Optional, Any, Dict
from pathlib import Path
import asyncio
import logging
import sys
import os
import time

# Import Deep Agents
try:
    from deepagents import create_deep_agent
    DEEP_AGENTS_AVAILABLE = True
except ImportError:
    try:
        # Try alternative import
        project_root = Path(__file__).parent.parent.parent.parent.parent
        sys.path.insert(0, str(project_root))
        from deepagents import create_deep_agent
        DEEP_AGENTS_AVAILABLE = True
    except ImportError as e:
        logging.warning(f"Deep Agents not available: {e}. Install with: pip install deepagents")
        DEEP_AGENTS_AVAILABLE = False
        create_deep_agent = None

# HTTP client for RAG service API calls
try:
    import httpx  # noqa: F401
    HTTPX_AVAILABLE = True
except ImportError:
    logging.warning("httpx not available - RAG API calls will fail")
    HTTPX_AVAILABLE = False

# Import BaseAgent - ensure path is set
_agent_framework_path = str(Path(__file__).parent.parent.parent.parent.parent / "packages" / "agent-framework" / "src")
if _agent_framework_path not in sys.path:
    sys.path.insert(0, _agent_framework_path)

try:
    from identity.card import Skill, TrustLevel, ActionType
    from base.agent import BaseAgent, AgentResult, AgentContext
    BASE_AGENT_AVAILABLE = True
except ImportError:
    try:
        # Fallback to alternative import path
        from identity import Skill, TrustLevel, ActionType
        from base import BaseAgent, AgentResult, AgentContext
        BASE_AGENT_AVAILABLE = True
    except ImportError:
        BASE_AGENT_AVAILABLE = False
        BaseAgent = None
        AgentResult = None
        AgentContext = None

from ..llm_factory import create_llm_settings  # noqa: E402
from ..middleware import ComplianceMiddleware, GuardrailsMiddleware  # noqa: E402

logger = logging.getLogger(__name__)


# RAG Service API URL - use HTTP calls to the unified RAG service
# This ensures all services use the same RAG instance
RAG_SERVICE_URL = os.getenv("RAG_SERVICE_URL", "http://localhost:8002")

# UI API URL for Nango integrations
UI_API_URL = os.getenv("UI_API_URL", "http://localhost:3000")


def knowledge_search(
    query: str,
    top_k: int = 5,
    filters: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Search UPLOADED DOCUMENTS in the knowledge base (NOT for live emails/integrations).

    ⚠️ CRITICAL: This tool is ONLY for documents uploaded to the knowledge base.

    DO NOT USE THIS TOOL FOR:
    - ❌ Emails (Gmail, Zoho) - Use list_gmail_messages() or list_zoho_messages() instead
    - ❌ GitHub repositories - Use list_github_repos() instead
    - ❌ Slack messages - Use list_slack_messages() instead
    - ❌ Google Drive files - Use list_drive_files() instead
    - ❌ Any live integration data - Use the specific MCP integration tool

    USE THIS TOOL FOR:
    - ✅ PDFs, Word docs, text files uploaded to knowledge base
    - ✅ Meeting transcripts stored in knowledge base
    - ✅ Research papers, reports, notes in knowledge base

    If user asks about "emails", "messages", "repos", "meetings", or any live data,
    DO NOT call this tool - it will return empty results!

    Args:
        query: The search query
        top_k: Number of results to return (default: 5)
        filters: Optional metadata filters (e.g., {"session_id": "123"})

    Returns:
        Dictionary with answer, sources, and metadata from UPLOADED documents only
    """
    logger.info(f"🔍 Knowledge search called with query: '{query}', top_k: {top_k}, filters: {filters}")

    # Check if query is asking for live integration data
    integration_keywords = ['email', 'mail', 'gmail', 'zoho', 'github', 'repo', 'repository',
                           'slack', 'message', 'chat', 'teams', 'drive', 'zoom', 'meeting',
                           'clickup', 'task', 'jira', 'confluence']
    query_lower = query.lower()

    if any(keyword in query_lower for keyword in integration_keywords):
        logger.warning(f"⚠️ knowledge_search called with integration-related query: '{query}'")
        logger.warning(f"⚠️ This tool should NOT be used for live integration data!")

        # Raise an exception so the agent knows this is an ERROR and should try a different tool
        error_msg = f"""ERROR: Wrong tool selected!

This query is asking for LIVE integration data (emails, repos, messages, etc.),
but knowledge_search only searches UPLOADED documents.

Please use the correct integration tool:
- For emails: list_gmail_messages() or list_zoho_messages()
- For GitHub: list_github_repos()
- For Slack: list_slack_messages()
- For Drive: list_drive_files()

Query: "{query}"

DO NOT use knowledge_search for live data. Try again with the correct tool."""

        # Return error as the answer so agent sees it clearly
        raise ValueError(error_msg)

    if not HTTPX_AVAILABLE:
        logger.error("❌ httpx not available - cannot call RAG service")
        return {
            "answer": "Knowledge base is currently unavailable (httpx not installed).",
            "sources": [],
            "error": "httpx not available",
        }

    import httpx
    import time
    from services.shared.call_logger import CallLogger

    # Extract agent_id from filters if present
    agent_id = None
    document_id = None
    session_id = None
    if filters:
        if "agent_id" in filters:
            agent_id = filters.get("agent_id")
            logger.info(f"🔍 [knowledge_search] Agent ID found in filters: {agent_id}")
        else:
            logger.info(f"🔍 [knowledge_search] No agent_id in filters - will use default collection and filter out agent-specific docs")
        if "document_id" in filters:
            document_id = filters.get("document_id")
            logger.info(f"🔍 [knowledge_search] Document ID found in filters: {document_id}")
        else:
            logger.info(f"🔍 [knowledge_search] No document_id in filters - will use default collection and filter out document-specific docs")
        if "session_id" in filters:
            session_id = filters.get("session_id")
            logger.info(f"🔍 [knowledge_search] Session ID found in filters: {session_id}")
        else:
            logger.info(f"🔍 [knowledge_search] No session_id in filters - will use default collection and filter out session-specific docs")
    else:
        import json
        logger.error(f"No filters are provided to knowledge_search {filters}")
    start_time = time.time()
    error = None
    
    # Call the RAG service API with skip_llm=True
    # This skips LLM synthesis in RAG since the Research agent will use its own LLM
    try:
        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                f"{RAG_SERVICE_URL}/api/rag/query",
                json={
                    "query": query,
                    "top_k": top_k,
                    "filters": filters,
                    "skip_llm": True,  # Skip RAG's LLM to avoid double processing
                    "agent_id": agent_id,  # Pass agent_id for isolated collection
                    "document_id": document_id,  # Pass document_id for isolated collection
                    "session_id": session_id,  # Pass session_id for isolated collection
                }
            )
            response.raise_for_status()
            rag_response = response.json()

        # Extract response data
        answer = rag_response.get("answer", "No answer available")
        sources = rag_response.get("sources", [])
        confidence = rag_response.get("confidence", 0.0)
        retrieval_stats = rag_response.get("retrieval_stats", {})
        
        duration_ms = (time.time() - start_time) * 1000
        
        # Build result dict for logging
        result_dict = {
            "answer": answer,
            "sources": sources,
            "confidence": confidence,
            "retrieval_stats": retrieval_stats,
        }
        
        # Log retrieval results
        logger.info("✅ Knowledge search completed via RAG service API")
        logger.info(f"   📊 Confidence: {confidence:.2f}")
        logger.info(f"   📚 Sources found: {len(sources)}")
        logger.info(f"   📈 Retrieval stats: {retrieval_stats}")

        if sources:
            logger.info("   📋 Retrieved sources:")
            for i, source in enumerate(sources, 1):
                transcript_id = source.get("transcript_id", "unknown")
                score = source.get("score", 0.0)
                preview = source.get("preview", "")[:100]
                logger.info(f"      [{i}] Transcript: {transcript_id}, Score: {score:.3f}, Preview: {preview}...")
        else:
            logger.warning("   ⚠️  No sources retrieved from knowledge base")
        
        # Log the call
        CallLogger.log_knowledge_base_call(
            query=query,
            top_k=top_k,
            filters=filters,
            result=result_dict,
            duration_ms=duration_ms,
            agent_id=agent_id,
            session_id=filters.get("session_id") if filters else None,
            error=None,
        )
        
        return {
            "answer": answer,
            "sources": sources,
            "confidence": confidence,
            "retrieval_stats": retrieval_stats,
        }
    except httpx.HTTPStatusError as e:
        error = e
        duration_ms = (time.time() - start_time) * 1000
        logger.error(f"❌ RAG service returned error: {e.response.status_code} - {e.response.text}")
        
        error_result = {
            "answer": f"Error from knowledge base service: {e.response.status_code}",
            "sources": [],
            "error": str(e),
        }
        
        # Log the failed call
        CallLogger.log_knowledge_base_call(
            query=query,
            top_k=top_k,
            filters=filters,
            result=error_result,
            duration_ms=duration_ms,
            agent_id=agent_id,
            session_id=filters.get("session_id") if filters else None,
            error=error,
        )
        
        return error_result
    except httpx.ConnectError as e:
        error = e
        duration_ms = (time.time() - start_time) * 1000
        logger.error(f"❌ Cannot connect to RAG service at {RAG_SERVICE_URL}: {e}")
        
        error_result = {
            "answer": "Knowledge base service is not available. Please ensure the RAG service is running.",
            "sources": [],
            "error": f"Connection error: {e}",
        }
        
        # Log the failed call
        CallLogger.log_knowledge_base_call(
            query=query,
            top_k=top_k,
            filters=filters,
            result=error_result,
            duration_ms=duration_ms,
            agent_id=agent_id,
            session_id=filters.get("session_id") if filters else None,
            error=error,
        )
        
        return error_result
    except Exception as e:
        error = e
        duration_ms = (time.time() - start_time) * 1000
        logger.error(f"❌ Knowledge search failed: {e}", exc_info=True)
        
        error_result = {
            "answer": f"Error searching knowledge base: {str(e)}",
            "sources": [],
            "error": str(e),
        }
        
        # Log the failed call
        CallLogger.log_knowledge_base_call(
            query=query,
            top_k=top_k,
            filters=filters,
            result=error_result,
            duration_ms=duration_ms,
            agent_id=agent_id,
            session_id=filters.get("session_id") if filters else None,
            error=error,
        )
        
        return error_result


def query_knowledge_base(
    question: str,
    max_results: int = 5,
    filters: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Query the knowledge base and return a formatted answer with sources.

    Args:
        question: The research question
        max_results: Maximum number of sources to include
        filters: Optional metadata filters (e.g., {"session_id": "123"})
            "agent_id": agent_id,  # Pass agent_id for isolated collection
            "document_id": document_id,  # Pass document_id for isolated collection
            "session_id": session_id,  # Pass session_id for isolated collection

    Returns:
        Formatted string with answer and source citations
    """
    result = knowledge_search(question, top_k=max_results, filters=filters if filters else None)

    if result.get("error"):
        return result["answer"]

    # Format response with sources
    response_parts = [result["answer"]]

    if result.get("sources"):
        response_parts.append("\n\n--- Sources ---")
        for i, source in enumerate(result["sources"][:max_results], 1):
            transcript_id = source.get("transcript_id", "unknown")
            score = source.get("score", 0.0)
            preview = source.get("preview", "")
            response_parts.append(
                f"\n[{i}] Transcript: {transcript_id} (Relevance: {score:.2f})\n   {preview}"
            )

    return "\n".join(response_parts)


def get_github_repos(
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Fetch GitHub repositories for the connected user via Nango integration.

    This tool uses the Nango OAuth connection to fetch the user's GitHub repositories.
    The user must have connected their GitHub account via the Integrations panel first.

    Args:
        user_id: Optional user ID to fetch repos for (uses default connection if not provided)

    Returns:
        Dictionary with repos list and connection info
    """
    logger.info(f"🐙 Fetching GitHub repos for user: {user_id or 'default'}")

    if not HTTPX_AVAILABLE:
        logger.error("❌ httpx not available - cannot fetch GitHub repos")
        return {
            "error": "HTTP client not available",
            "repos": [],
        }

    try:
        import httpx

        # Call the UI API endpoint that handles Nango proxy
        url = f"{UI_API_URL}/api/nango/github/repos"
        if user_id:
            url += f"?userId={user_id}"

        with httpx.Client(timeout=30.0) as client:
            response = client.get(url)

            if response.status_code == 404:
                return {
                    "error": "No GitHub connection found. Please connect GitHub via Integrations first.",
                    "repos": [],
                    "help": "Go to /studio, click Integrations, and connect your GitHub account.",
                }

            response.raise_for_status()
            data = response.json()

        repos = data.get("repos", [])
        logger.info(f"✅ Retrieved {len(repos)} GitHub repositories")

        # Format repos for easy reading
        formatted_repos = []
        for repo in repos:
            formatted_repos.append({
                "name": repo.get("name"),
                "full_name": repo.get("full_name"),
                "description": repo.get("description") or "No description",
                "url": repo.get("html_url"),
                "language": repo.get("language") or "Unknown",
                "stars": repo.get("stargazers_count", 0),
                "forks": repo.get("forks_count", 0),
                "private": repo.get("private", False),
                "updated_at": repo.get("updated_at"),
            })

        return {
            "repos": formatted_repos,
            "total": len(formatted_repos),
            "connection": data.get("connection", {}),
        }
    except httpx.HTTPStatusError as e:
        logger.error(f"❌ GitHub API error: {e.response.status_code}")
        return {
            "error": f"GitHub API error: {e.response.status_code}",
            "repos": [],
        }
    except httpx.ConnectError as e:
        logger.error(f"❌ Cannot connect to UI API: {e}")
        return {
            "error": "Cannot connect to the application API. Make sure the UI is running.",
            "repos": [],
        }
    except Exception as e:
        logger.error(f"❌ Failed to fetch GitHub repos: {e}")
        return {
            "error": str(e),
            "repos": [],
        }


def list_github_repos(user_id: Optional[str] = None) -> str:
    """
    List GitHub repositories for the connected user in a human-readable format.

    Args:
        user_id: Optional user ID (uses default connection if not provided)

    Returns:
        Formatted string listing all repositories
    """
    result = get_github_repos(user_id)

    if result.get("error"):
        return f"❌ Error: {result['error']}\n\n{result.get('help', '')}"

    repos = result.get("repos", [])
    if not repos:
        return "No repositories found for this GitHub account."

    # Format the output
    lines = [f"📚 Found {len(repos)} GitHub repositories:\n"]

    for i, repo in enumerate(repos, 1):
        visibility = "🔒 Private" if repo.get("private") else "🌍 Public"
        stars = repo.get("stars", 0)
        lang = repo.get("language", "Unknown")

        lines.append(f"\n{i}. **{repo['name']}** ({visibility})")
        lines.append(f"   📝 {repo.get('description', 'No description')}")
        lines.append(f"   🔗 {repo.get('url', 'N/A')}")
        lines.append(f"   💻 Language: {lang} | ⭐ Stars: {stars}")

    return "\n".join(lines)


def get_gmail_messages(
    user_id: Optional[str] = None,
    max_results: int = 10,
    query: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Fetch Gmail messages for the connected user via Nango integration.

    This tool uses the Nango OAuth connection to fetch the user's Gmail messages.
    The user must have connected their Gmail account via the Integrations panel first.

    Args:
        user_id: Optional user ID to fetch emails for
        max_results: Maximum number of messages to fetch (default: 10)
        query: Optional Gmail search query (e.g., "from:someone@example.com")

    Returns:
        Dictionary with messages list and connection info
    """
    logger.info(f"📧 Fetching Gmail messages for user: {user_id or 'default'}")

    if not HTTPX_AVAILABLE:
        logger.error("❌ httpx not available - cannot fetch Gmail messages")
        return {"error": "HTTP client not available", "messages": []}

    try:
        import httpx

        url = f"{UI_API_URL}/api/nango/gmail/messages?maxResults={max_results}"
        if user_id:
            url += f"&userId={user_id}"
        if query:
            url += f"&q={query}"

        with httpx.Client(timeout=30.0) as client:
            response = client.get(url)

            if response.status_code == 404:
                return {
                    "error": "No Gmail connection found. Please connect Gmail via Integrations first.",
                    "messages": [],
                    "help": "Go to /studio, click Integrations, and connect your Gmail account.",
                }

            response.raise_for_status()
            return response.json()

    except Exception as e:
        logger.error(f"❌ Failed to fetch Gmail messages: {e}")
        return {"error": str(e), "messages": []}


def list_gmail_messages(
    user_id: Optional[str] = None,
    max_results: int = 10,
    query: Optional[str] = None,
) -> str:
    """
    List Gmail messages for the connected user in a human-readable format.

    Args:
        user_id: Optional user ID
        max_results: Maximum number of messages (default: 10)
        query: Optional Gmail search query

    Returns:
        Formatted string listing emails
    """
    result = get_gmail_messages(user_id, max_results, query)

    if result.get("error"):
        return f"❌ Error: {result['error']}\n\n{result.get('help', '')}"

    messages = result.get("messages", [])
    if not messages:
        return "No emails found in Gmail."

    lines = [f"📬 Found {len(messages)} Gmail messages:\n"]

    for i, msg in enumerate(messages, 1):
        lines.append(f"\n{i}. **{msg.get('subject', 'No Subject')}**")
        lines.append(f"   📤 From: {msg.get('from', 'Unknown')}")
        lines.append(f"   📅 Date: {msg.get('date', 'Unknown')}")
        if msg.get('snippet'):
            lines.append(f"   📝 {msg['snippet'][:100]}...")

    return "\n".join(lines)


def send_gmail_message(
    user_id: Optional[str] = None,
    to: str = "",
    subject: str = "",
    body: str = "",
    cc: Optional[str] = None,
    bcc: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Send an email via Gmail using the connected user's account.

    This tool uses the Nango OAuth connection to send emails through Gmail.
    The user must have connected their Gmail account via the Integrations panel first.

    Args:
        user_id: Optional user ID (auto-provided by system)
        to: Recipient email address (REQUIRED)
        subject: Email subject line (REQUIRED)
        body: Email body content (REQUIRED)
        cc: Optional CC recipients (comma-separated)
        bcc: Optional BCC recipients (comma-separated)

    Returns:
        Dictionary with success status and message details
    """
    logger.info(f"📤 Sending Gmail message for user: {user_id or 'default'} to: {to}")

    if not to:
        return {"error": "Recipient email address (to) is required", "success": False}
    if not subject:
        return {"error": "Email subject is required", "success": False}
    if not body:
        return {"error": "Email body is required", "success": False}

    if not HTTPX_AVAILABLE:
        logger.error("❌ httpx not available - cannot send Gmail message")
        return {"error": "HTTP client not available", "success": False}

    try:
        import httpx

        # Use the UI API proxy (same as list_gmail_messages) - works reliably
        url = f"{UI_API_URL}/api/nango/gmail/send"
        
        payload = {
            "userId": user_id,
            "to": to,
            "subject": subject,
            "body": body,
        }
        
        if cc:
            payload["cc"] = cc
        if bcc:
            payload["bcc"] = bcc

        with httpx.Client(timeout=30.0) as client:
            response = client.post(url, json=payload)
            
            if response.status_code == 404:
                return {
                    "error": "No Gmail connection found. Please connect Gmail via Integrations first.",
                    "success": False,
                    "help": "Go to Studio → Integrations → Connect Gmail"
                }
            
            result = response.json()
            
            if response.status_code >= 400:
                error_msg = result.get("error", f"Gmail API error: {response.status_code}")
                return {
                    "error": error_msg,
                    "success": False,
                    "details": result.get("details", ""),
                    "help": result.get("help", "")
                }
            
            if result.get("success"):
                return {
                    "success": True,
                    "message": f"✅ Email sent successfully to {to}",
                    "messageId": result.get("messageId"),
                    "threadId": result.get("threadId"),
                }
            else:
                return {
                    "success": False,
                    "error": result.get("error", "Unknown error sending email"),
                    "details": result.get("details", ""),
                }

    except Exception as e:
        logger.error(f"❌ Failed to send Gmail message: {e}")
        return {"error": str(e), "success": False}


def get_zoho_messages(
    user_id: Optional[str] = None,
    limit: int = 10,
) -> Dict[str, Any]:
    """
    Fetch Zoho Mail messages for the connected user via Nango integration.

    Args:
        user_id: Optional user ID to fetch emails for
        limit: Maximum number of messages to fetch (default: 10)

    Returns:
        Dictionary with messages list and connection info
    """
    logger.info(f"📧 Fetching Zoho Mail messages for user: {user_id or 'default'}")

    if not HTTPX_AVAILABLE:
        logger.error("❌ httpx not available - cannot fetch Zoho messages")
        return {"error": "HTTP client not available", "messages": []}

    try:
        import httpx

        url = f"{UI_API_URL}/api/nango/zoho/messages?limit={limit}"
        if user_id:
            url += f"&userId={user_id}"

        with httpx.Client(timeout=30.0) as client:
            response = client.get(url)

            if response.status_code == 404:
                return {
                    "error": "No Zoho Mail connection found. Please connect Zoho Mail via Integrations first.",
                    "messages": [],
                    "help": "Go to /studio, click Integrations, and connect your Zoho Mail account.",
                }

            response.raise_for_status()
            return response.json()

    except Exception as e:
        logger.error(f"❌ Failed to fetch Zoho Mail messages: {e}")
        return {"error": str(e), "messages": []}


def list_zoho_messages(user_id: Optional[str] = None, limit: int = 10) -> str:
    """
    List Zoho Mail messages for the connected user in a human-readable format.

    Args:
        user_id: Optional user ID
        limit: Maximum number of messages (default: 10)

    Returns:
        Formatted string listing emails
    """
    result = get_zoho_messages(user_id, limit)

    if result.get("error"):
        return f"❌ Error: {result['error']}\n\n{result.get('help', '')}"

    messages = result.get("messages", [])
    if not messages:
        return "No emails found in Zoho Mail."

    lines = [f"📬 Found {len(messages)} Zoho Mail messages:\n"]

    for i, msg in enumerate(messages, 1):
        lines.append(f"\n{i}. **{msg.get('subject', 'No Subject')}**")
        lines.append(f"   📤 From: {msg.get('from', 'Unknown')}")
        lines.append(f"   📅 Date: {msg.get('date', 'Unknown')}")
        if msg.get('snippet'):
            lines.append(f"   📝 {msg['snippet'][:100]}...")

    return "\n".join(lines)


# ============ SLACK INTEGRATION ============

def get_slack_messages(
    user_id: Optional[str] = None,
    channel: Optional[str] = None,
    limit: int = 20,
) -> Dict[str, Any]:
    """
    Fetch Slack messages for the connected user via Nango integration.

    Args:
        user_id: Optional user ID
        channel: Optional channel name or ID to fetch from
        limit: Maximum number of messages (default: 20)

    Returns:
        Dictionary with messages list and connection info
    """
    logger.info(f"💬 Fetching Slack messages for user: {user_id or 'default'}")

    if not HTTPX_AVAILABLE:
        return {"error": "HTTP client not available", "messages": []}

    try:
        import httpx

        url = f"{UI_API_URL}/api/nango/slack/messages?limit={limit}"
        if user_id:
            url += f"&userId={user_id}"
        if channel:
            url += f"&channel={channel}"

        with httpx.Client(timeout=30.0) as client:
            response = client.get(url)

            if response.status_code == 404:
                return {
                    "error": "No Slack connection found. Please connect Slack via Integrations first.",
                    "messages": [],
                    "help": "Go to /studio, click Integrations, and connect your Slack account.",
                }

            response.raise_for_status()
            return response.json()

    except Exception as e:
        logger.error(f"❌ Failed to fetch Slack messages: {e}")
        return {"error": str(e), "messages": []}


def list_slack_messages(
    user_id: Optional[str] = None,
    channel: Optional[str] = None,
    limit: int = 20,
) -> str:
    """
    List Slack messages in a human-readable format.

    Args:
        user_id: Optional user ID
        channel: Optional channel name to filter
        limit: Maximum number of messages (default: 20)

    Returns:
        Formatted string listing Slack messages
    """
    result = get_slack_messages(user_id, channel, limit)

    if result.get("error"):
        return f"❌ Error: {result['error']}\n\n{result.get('help', '')}"

    messages = result.get("messages", [])
    if not messages:
        return "No messages found in Slack."

    lines = [f"💬 Found {len(messages)} Slack messages:\n"]

    for i, msg in enumerate(messages, 1):
        lines.append(f"\n{i}. **{msg.get('channel', 'Unknown Channel')}**")
        lines.append(f"   👤 From: {msg.get('user', 'Unknown')}")
        lines.append(f"   📝 {msg.get('text', '')[:150]}...")
        lines.append(f"   🕐 {msg.get('timestamp', 'Unknown time')}")

    return "\n".join(lines)


def list_slack_channels(user_id: Optional[str] = None) -> str:
    """
    List Slack channels the user has access to.

    Args:
        user_id: Optional user ID

    Returns:
        Formatted string listing channels
    """
    logger.info(f"📢 Fetching Slack channels for user: {user_id or 'default'}")

    if not HTTPX_AVAILABLE:
        return "❌ HTTP client not available"

    try:
        import httpx

        url = f"{UI_API_URL}/api/nango/slack/channels"
        if user_id:
            url += f"?userId={user_id}"

        with httpx.Client(timeout=30.0) as client:
            response = client.get(url)

            if response.status_code == 404:
                return "❌ No Slack connection found. Please connect Slack via Integrations first."

            response.raise_for_status()
            data = response.json()

        channels = data.get("channels", [])
        if not channels:
            return "No channels found in Slack."

        lines = [f"📢 Found {len(channels)} Slack channels:\n"]
        for ch in channels:
            is_private = "🔒" if ch.get("is_private") else "🌍"
            lines.append(f"  {is_private} #{ch.get('name', 'unknown')} - {ch.get('purpose', {}).get('value', 'No description')[:50]}")

        return "\n".join(lines)

    except Exception as e:
        return f"❌ Failed to fetch Slack channels: {e}"


# ============ GOOGLE DRIVE INTEGRATION ============

def list_drive_files(
    user_id: Optional[str] = None,
    query: Optional[str] = None,
    limit: int = 20,
) -> str:
    """
    List Google Drive files for the connected user.

    Args:
        user_id: Optional user ID
        query: Optional search query (e.g., "name contains 'report'")
        limit: Maximum number of files (default: 20)

    Returns:
        Formatted string listing files
    """
    logger.info(f"📁 Fetching Google Drive files for user: {user_id or 'default'}")

    if not HTTPX_AVAILABLE:
        return "❌ HTTP client not available"

    try:
        import httpx

        url = f"{UI_API_URL}/api/nango/drive/files?limit={limit}"
        if user_id:
            url += f"&userId={user_id}"
        if query:
            url += f"&q={query}"

        with httpx.Client(timeout=30.0) as client:
            response = client.get(url)

            if response.status_code == 404:
                return "❌ No Google Drive connection found. Please connect Google Drive via Integrations first."

            response.raise_for_status()
            data = response.json()

        files = data.get("files", [])
        if not files:
            return "No files found in Google Drive."

        lines = [f"📁 Found {len(files)} Google Drive files:\n"]

        for i, f in enumerate(files, 1):
            mime = f.get("mimeType", "")
            icon = "📄" if "document" in mime else "📊" if "spreadsheet" in mime else "📁" if "folder" in mime else "📎"
            lines.append(f"\n{i}. {icon} **{f.get('name', 'Untitled')}**")
            lines.append(f"   📅 Modified: {f.get('modifiedTime', 'Unknown')[:10]}")
            if f.get("webViewLink"):
                lines.append(f"   🔗 {f['webViewLink']}")

        return "\n".join(lines)

    except Exception as e:
        return f"❌ Failed to fetch Google Drive files: {e}"


# ============ ZOOM INTEGRATION ============

def list_zoom_meetings(
    user_id: Optional[str] = None,
    meeting_type: str = "scheduled",
) -> str:
    """
    List Zoom meetings for the connected user.

    Args:
        user_id: Optional user ID
        meeting_type: Type of meetings ('scheduled', 'live', 'upcoming')

    Returns:
        Formatted string listing meetings
    """
    logger.info(f"🎥 Fetching Zoom meetings for user: {user_id or 'default'}")

    if not HTTPX_AVAILABLE:
        return "❌ HTTP client not available"

    try:
        import httpx

        url = f"{UI_API_URL}/api/nango/zoom/meetings?type={meeting_type}"
        if user_id:
            url += f"&userId={user_id}"

        with httpx.Client(timeout=30.0) as client:
            response = client.get(url)

            if response.status_code == 404:
                return "❌ No Zoom connection found. Please connect Zoom via Integrations first."

            response.raise_for_status()
            data = response.json()

        meetings = data.get("meetings", [])
        if not meetings:
            return f"No {meeting_type} Zoom meetings found."

        lines = [f"🎥 Found {len(meetings)} Zoom meetings:\n"]

        for i, m in enumerate(meetings, 1):
            lines.append(f"\n{i}. **{m.get('topic', 'Untitled Meeting')}**")
            lines.append(f"   📅 Start: {m.get('start_time', 'Not scheduled')}")
            lines.append(f"   ⏱️ Duration: {m.get('duration', 0)} minutes")
            if m.get("join_url"):
                lines.append(f"   🔗 Join: {m['join_url']}")

        return "\n".join(lines)

    except Exception as e:
        return f"❌ Failed to fetch Zoom meetings: {e}"


def list_zoom_recordings(user_id: Optional[str] = None) -> str:
    """
    List Zoom cloud recordings for the connected user.

    Args:
        user_id: Optional user ID

    Returns:
        Formatted string listing recordings
    """
    logger.info(f"🎬 Fetching Zoom recordings for user: {user_id or 'default'}")

    if not HTTPX_AVAILABLE:
        return "❌ HTTP client not available"

    try:
        import httpx

        url = f"{UI_API_URL}/api/nango/zoom/recordings"
        if user_id:
            url += f"?userId={user_id}"

        with httpx.Client(timeout=30.0) as client:
            response = client.get(url)

            if response.status_code == 404:
                return "❌ No Zoom connection found. Please connect Zoom via Integrations first."

            response.raise_for_status()
            data = response.json()

        recordings = data.get("recordings", [])
        if not recordings:
            return "No Zoom recordings found."

        lines = [f"🎬 Found {len(recordings)} Zoom recordings:\n"]

        for i, r in enumerate(recordings, 1):
            lines.append(f"\n{i}. **{r.get('topic', 'Untitled Recording')}**")
            lines.append(f"   📅 Date: {r.get('start_time', 'Unknown')[:10]}")
            lines.append(f"   ⏱️ Duration: {r.get('duration', 0)} minutes")
            if r.get("share_url"):
                lines.append(f"   🔗 {r['share_url']}")

        return "\n".join(lines)

    except Exception as e:
        return f"❌ Failed to fetch Zoom recordings: {e}"


# ============ CLICKUP INTEGRATION ============

def get_clickup_workspaces(user_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Get ClickUp workspaces for the connected user.

    Args:
        user_id: Optional user ID

    Returns:
        Dictionary with workspaces list
    """
    logger.info(f"📋 Fetching ClickUp workspaces for user: {user_id or 'default'}")

    if not HTTPX_AVAILABLE:
        return {"error": "HTTP client not available", "workspaces": []}

    try:
        import httpx

        url = f"{UI_API_URL}/api/nango/clickup/workspaces"
        if user_id:
            url += f"?userId={user_id}"

        with httpx.Client(timeout=30.0) as client:
            response = client.get(url)

            if response.status_code == 404:
                return {
                    "error": "No ClickUp connection found. Please connect ClickUp via Integrations first.",
                    "workspaces": [],
                    "help": "Go to /studio, click Integrations, and connect your ClickUp account.",
                }

            response.raise_for_status()
            return response.json()

    except Exception as e:
        logger.error(f"❌ Failed to fetch ClickUp workspaces: {e}")
        return {"error": str(e), "workspaces": []}


def list_clickup_workspaces(user_id: Optional[str] = None) -> str:
    """
    List ClickUp workspaces in a human-readable format.

    Args:
        user_id: Optional user ID

    Returns:
        Formatted string listing workspaces
    """
    result = get_clickup_workspaces(user_id)

    if result.get("error"):
        return f"❌ Error: {result['error']}\n\n{result.get('help', '')}"

    workspaces = result.get("workspaces", [])
    if not workspaces:
        return "No ClickUp workspaces found."

    lines = [f"📋 Found {len(workspaces)} ClickUp workspaces:\n"]

    for i, ws in enumerate(workspaces, 1):
        lines.append(f"\n{i}. **{ws.get('name', 'Unknown')}**")
        lines.append(f"   🆔 ID: {ws.get('id', 'N/A')}")
        lines.append(f"   👥 Members: {ws.get('members', 0)}")

    return "\n".join(lines)


def get_clickup_tasks(
    user_id: Optional[str] = None,
    list_id: Optional[str] = None,
    team_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Get ClickUp tasks for the connected user.

    Args:
        user_id: Optional user ID
        list_id: Optional list ID to get tasks from
        team_id: Optional team/workspace ID to get all tasks

    Returns:
        Dictionary with tasks list
    """
    logger.info(f"✅ Fetching ClickUp tasks for user: {user_id or 'default'}")

    if not HTTPX_AVAILABLE:
        return {"error": "HTTP client not available", "tasks": []}

    try:
        import httpx

        url = f"{UI_API_URL}/api/nango/clickup/tasks"
        params = []
        if user_id:
            params.append(f"userId={user_id}")
        if list_id:
            params.append(f"listId={list_id}")
        if team_id:
            params.append(f"teamId={team_id}")
        if params:
            url += "?" + "&".join(params)

        with httpx.Client(timeout=30.0) as client:
            response = client.get(url)

            if response.status_code == 404:
                return {
                    "error": "No ClickUp connection found. Please connect ClickUp via Integrations first.",
                    "tasks": [],
                    "help": "Go to /studio, click Integrations, and connect your ClickUp account.",
                }

            response.raise_for_status()
            return response.json()

    except Exception as e:
        logger.error(f"❌ Failed to fetch ClickUp tasks: {e}")
        return {"error": str(e), "tasks": []}


def list_clickup_tasks(
    user_id: Optional[str] = None,
    list_id: Optional[str] = None,
    team_id: Optional[str] = None,
) -> str:
    """
    List ClickUp tasks in a human-readable format.

    Args:
        user_id: Optional user ID
        list_id: Optional list ID to get tasks from
        team_id: Optional team/workspace ID

    Returns:
        Formatted string listing tasks
    """
    result = get_clickup_tasks(user_id, list_id, team_id)

    if result.get("error"):
        return f"❌ Error: {result['error']}\n\n{result.get('help', '')}"

    tasks = result.get("tasks", [])
    if not tasks:
        return "No ClickUp tasks found."

    lines = [f"✅ Found {len(tasks)} ClickUp tasks:\n"]

    for i, task in enumerate(tasks, 1):
        status = task.get("status", "Unknown")
        priority = task.get("priority", "None")
        lines.append(f"\n{i}. **{task.get('name', 'Untitled')}**")
        lines.append(f"   📊 Status: {status} | Priority: {priority}")
        if task.get("assignees"):
            lines.append(f"   👤 Assignees: {', '.join(task['assignees'])}")
        if task.get("due_date"):
            lines.append(f"   📅 Due: {task['due_date']}")
        if task.get("url"):
            lines.append(f"   🔗 {task['url']}")

    return "\n".join(lines)


# ============ MICROSOFT TEAMS INTEGRATION ============

def list_teams_messages(
    user_id: Optional[str] = None,
    limit: int = 20,
) -> str:
    """
    List Microsoft Teams chat messages for the connected user.

    Args:
        user_id: Optional user ID
        limit: Maximum number of messages (default: 20)

    Returns:
        Formatted string listing messages
    """
    logger.info(f"💼 Fetching Teams messages for user: {user_id or 'default'}")

    if not HTTPX_AVAILABLE:
        return "❌ HTTP client not available"

    try:
        import httpx

        url = f"{UI_API_URL}/api/nango/teams/messages?limit={limit}"
        if user_id:
            url += f"&userId={user_id}"

        with httpx.Client(timeout=30.0) as client:
            response = client.get(url)

            if response.status_code == 404:
                return "❌ No Microsoft Teams connection found. Please connect Teams via Integrations first."

            response.raise_for_status()
            data = response.json()

        messages = data.get("messages", [])
        if not messages:
            return "No Teams messages found."

        lines = [f"💼 Found {len(messages)} Teams messages:\n"]

        for i, msg in enumerate(messages, 1):
            lines.append(f"\n{i}. **{msg.get('chat', 'Unknown Chat')}**")
            lines.append(f"   👤 From: {msg.get('from', {}).get('displayName', 'Unknown')}")
            lines.append(f"   📝 {msg.get('body', {}).get('content', '')[:100]}...")
            lines.append(f"   🕐 {msg.get('createdDateTime', 'Unknown')}")

        return "\n".join(lines)

    except Exception as e:
        return f"❌ Failed to fetch Teams messages: {e}"


def list_teams_channels(user_id: Optional[str] = None) -> str:
    """
    List Microsoft Teams channels the user has access to.

    Args:
        user_id: Optional user ID

    Returns:
        Formatted string listing channels
    """
    logger.info(f"📺 Fetching Teams channels for user: {user_id or 'default'}")

    if not HTTPX_AVAILABLE:
        return "❌ HTTP client not available"

    try:
        import httpx

        url = f"{UI_API_URL}/api/nango/teams/channels"
        if user_id:
            url += f"?userId={user_id}"

        with httpx.Client(timeout=30.0) as client:
            response = client.get(url)

            if response.status_code == 404:
                return "❌ No Microsoft Teams connection found. Please connect Teams via Integrations first."

            response.raise_for_status()
            data = response.json()

        teams = data.get("teams", [])
        if not teams:
            return "No Teams found."

        lines = [f"📺 Found {len(teams)} Teams:\n"]

        for team in teams:
            lines.append(f"\n🏢 **{team.get('displayName', 'Unknown Team')}**")
            channels = team.get("channels", [])
            for ch in channels[:5]:  # Limit to 5 channels per team
                lines.append(f"   📢 #{ch.get('displayName', 'unknown')}")

        return "\n".join(lines)

    except Exception as e:
        return f"❌ Failed to fetch Teams channels: {e}"


# ============ DATABASE INTEGRATIONS ============

def query_postgresql(
    query: str,
    limit: int = 100,
) -> str:
    """
    Execute a read-only SQL query against the PostgreSQL database.

    IMPORTANT: Only SELECT queries are allowed for security.

    Args:
        query: SQL SELECT query to execute
        limit: Maximum rows to return (default: 100)

    Returns:
        Formatted query results
    """
    logger.info(f"🐘 Executing PostgreSQL query: {query[:100]}...")

    # Security check - only allow SELECT
    query_lower = query.strip().lower()
    if not query_lower.startswith("select"):
        return "❌ Security Error: Only SELECT queries are allowed."

    if any(keyword in query_lower for keyword in ["drop", "delete", "update", "insert", "truncate", "alter"]):
        return "❌ Security Error: Modification queries are not allowed."

    if not HTTPX_AVAILABLE:
        return "❌ HTTP client not available"

    try:
        import httpx

        with httpx.Client(timeout=60.0) as client:
            response = client.post(
                f"{RAG_SERVICE_URL}/api/database/query",
                json={"query": query, "limit": limit}
            )

            if response.status_code == 404:
                return "❌ Database query endpoint not available."

            response.raise_for_status()
            data = response.json()

        rows = data.get("rows", [])
        columns = data.get("columns", [])

        if not rows:
            return "Query returned no results."

        # Format as table
        lines = [f"🐘 Query returned {len(rows)} rows:\n"]

        # Header
        if columns:
            lines.append(" | ".join(str(c) for c in columns))
            lines.append("-" * 50)

        # Rows (limit display)
        for row in rows[:20]:
            if isinstance(row, dict):
                lines.append(" | ".join(str(v)[:30] for v in row.values()))
            else:
                lines.append(" | ".join(str(v)[:30] for v in row))

        if len(rows) > 20:
            lines.append(f"\n... and {len(rows) - 20} more rows")

        return "\n".join(lines)

    except Exception as e:
        return f"❌ Database query failed: {e}"


def query_neo4j(
    cypher_query: str,
    limit: int = 100,
) -> str:
    """
    Execute a Cypher query against the Neo4j graph database.

    IMPORTANT: Only MATCH/RETURN queries are allowed for security.

    Args:
        cypher_query: Cypher query (MATCH ... RETURN ...)
        limit: Maximum results to return (default: 100)

    Returns:
        Formatted query results
    """
    logger.info(f"🔷 Executing Neo4j query: {cypher_query[:100]}...")

    # Security check
    query_lower = cypher_query.strip().lower()
    if any(keyword in query_lower for keyword in ["create", "delete", "merge", "set", "remove", "detach"]):
        return "❌ Security Error: Only read queries (MATCH/RETURN) are allowed."

    if not HTTPX_AVAILABLE:
        return "❌ HTTP client not available"

    try:
        import httpx

        with httpx.Client(timeout=60.0) as client:
            response = client.post(
                f"{RAG_SERVICE_URL}/api/neo4j/query",
                json={"query": cypher_query, "limit": limit}
            )

            if response.status_code == 404:
                return "❌ Neo4j query endpoint not available."

            response.raise_for_status()
            data = response.json()

        records = data.get("records", [])

        if not records:
            return "Cypher query returned no results."

        lines = [f"🔷 Query returned {len(records)} records:\n"]

        for i, record in enumerate(records[:20], 1):
            lines.append(f"{i}. {record}")

        if len(records) > 20:
            lines.append(f"\n... and {len(records) - 20} more records")

        return "\n".join(lines)

    except Exception as e:
        return f"❌ Neo4j query failed: {e}"


# ============ LOCAL FILESYSTEM INTEGRATION ============

def list_local_files(
    path: str = ".",
    pattern: str = "*",
) -> str:
    """
    List files in the local filesystem (within allowed directories).

    Args:
        path: Directory path to list (default: current directory)
        pattern: Glob pattern to filter files (default: "*")

    Returns:
        Formatted list of files
    """
    logger.info(f"📂 Listing local files in: {path} with pattern: {pattern}")

    try:
        from pathlib import Path as PathLib

        # Get project root (4 levels up from this file: agents/src/agents/research_agent.py)
        project_root = PathLib(__file__).parent.parent.parent.parent.parent

        # Handle special paths - if path starts with "data", resolve relative to project root
        if path in [".", "data", "data/", "./data", "/data"]:
            base_path = project_root / "data"
        elif path.startswith("data/") or path.startswith("./data/"):
            relative_path = path.replace("./data/", "").replace("data/", "")
            base_path = project_root / "data" / relative_path
        elif path.startswith("uploads") or path.startswith("./uploads"):
            relative_path = path.replace("./uploads/", "").replace("uploads/", "").replace("./uploads", "").replace("uploads", "")
            base_path = project_root / "data" / "uploads" / relative_path if relative_path else project_root / "data" / "uploads"
        else:
            base_path = PathLib(path).resolve()

        # Security: Only allow access to specific directories
        allowed_roots = [
            (project_root / "data").resolve(),
            (project_root / "uploads").resolve(),
            (project_root / "exports").resolve(),
        ]

        # Check if path is under allowed roots
        is_allowed = any(
            str(base_path).startswith(str(root))
            for root in allowed_roots
            if root.exists()
        )

        if not is_allowed and str(base_path) != str(PathLib(".").resolve()):
            return "❌ Access denied. Only these directories are accessible: data/, uploads/, exports/"

        if not base_path.exists():
            return f"❌ Directory not found: {path}"

        files = list(base_path.glob(pattern))[:50]  # Limit to 50 files

        if not files:
            return f"No files matching '{pattern}' in {path}"

        lines = [f"📂 Found {len(files)} files in {path}:\n"]

        for f in files:
            if f.is_dir():
                lines.append(f"  📁 {f.name}/")
            else:
                size = f.stat().st_size
                size_str = f"{size/1024:.1f}KB" if size > 1024 else f"{size}B"
                lines.append(f"  📄 {f.name} ({size_str})")

        return "\n".join(lines)

    except Exception as e:
        return f"❌ Failed to list files: {e}"


class ResearchAgent(BaseAgent):
    """Research Agent using LangChain Deep Agents with RAG integration."""

    def __init__(self, session_id: Optional[str] = None, user_id: Optional[str] = None, enable_memory: bool = True, document_id: Optional[str] = None, agent_id: Optional[str] = None):
        if not DEEP_AGENTS_AVAILABLE:
            raise ImportError(
                "Deep Agents not available. Install with: pip install deepagents"
            )

        if not BASE_AGENT_AVAILABLE:
            raise ImportError(
                "BaseAgent not available. Cannot initialize ResearchAgent without BaseAgent."
            )

        # Store session_id and user_id for scoped access to data
        self.session_id = session_id or "default"
        self.user_id = user_id  # For accessing user's emails, repos, etc.
        self.enable_memory = enable_memory
        self.memory_manager = None  # Will be initialized if memory is enabled
        self.document_id = document_id  # For document-specific RAG filtering
        self._rag_agent_id = agent_id  # For agent-specific RAG filtering (avoid conflict with BaseAgent.agent_id property)
        
        if document_id:
            logger.info(f"🔍 [ResearchAgent] Document ID found: {document_id}")
        else:
            logger.info(f"🔍 [ResearchAgent] No document ID provided")
        
        if agent_id:
            logger.info(f"🔍 [ResearchAgent] Agent ID found: {agent_id}")
        else:
            logger.info(f"🔍 [ResearchAgent] No agent ID provided")
        
        # Get LLM settings
        llm_settings = create_llm_settings()
        
        # Define skills for the research agent
        skills = [
            Skill(
                name="research",
                confidence_score=0.90,
                input_types=["text/plain"],
                output_types=["text/plain", "application/json"],
                description="Conduct thorough research using knowledge base and provide comprehensive, well-cited answers",
            ),
            Skill(
                name="knowledge_base_query",
                confidence_score=0.85,
                input_types=["text/plain"],
                output_types=["text/plain"],
                description="Query knowledge base using RAG for information retrieval with source citations",
            ),
            Skill(
                name="synthesis",
                confidence_score=0.88,
                input_types=["text/plain"],
                output_types=["text/plain"],
                description="Synthesize information from multiple sources into coherent, well-structured responses",
            ),
        ]
        
        # Initialize BaseAgent with identity card
        super().__init__(
            name="research-agent",
            agent_type="research",
            version="1.0.0",
            skills=skills,
            supported_actions=[ActionType.READ, ActionType.EXECUTE],
            trust_level=TrustLevel.VERIFIED,
            domain="research",
            llm_settings=llm_settings,
            default_temperature=0.3,  # Research agents benefit from lower temperature for accuracy
        )
        
        # System prompt for the research agent - comprehensive tool documentation
        research_instructions = """You are an expert research assistant for the Intellibooks Platform.
Your job is to conduct thorough research using all available knowledge sources and connected integrations, then provide comprehensive, well-cited answers.

## TOOL SELECTION DECISION TREE

When the user asks a question, follow this decision tree:

```
User Query
    │
    ├─► About stored info/memory? ──► Use filesystem tools (glob, read_file) on /memories/
    │
    ├─► About emails? ──► Which service?
    │       ├─► Gmail ──► list_gmail_messages()
    │       ├─► Zoho ──► list_zoho_messages()
    │       └─► Not sure ──► Ask user which email service
    │
    ├─► About code/repos? ──► list_github_repos()
    │
    ├─► About Slack? ──► list_slack_messages() or list_slack_channels()
    │
    ├─► About Teams? ──► list_teams_messages() or list_teams_channels()
    │
    ├─► About files/documents? ──► list_drive_files()
    │
    ├─► About meetings/recordings? ──► list_zoom_meetings() or list_zoom_recordings()
    │
    ├─► About tasks/projects (ClickUp)? ──► list_clickup_tasks() or list_clickup_workspaces()
    │
    ├─► About database data? ──► query_postgresql() or query_neo4j()
    │
    ├─► About documents/transcripts? ──► knowledge_search() or search_vector_store()
    │
    └─► General research? ──► knowledge_search() then synthesize
```

## AVAILABLE TOOLS BY CATEGORY

### 📁 FILESYSTEM & MEMORY (Always Available)
- `ls(path)`: List files in directory → `ls("/memories/")`
- `glob(pattern)`: Find files by pattern → `glob("/memories/*project*")`
- `read_file(path)`: Read file content → `read_file("/memories/user_info.json")`
- `write_file(path, content)`: Save data → `write_file("/memories/research.json", data)`
- `grep(pattern, path)`: Search text in files

### 📚 KNOWLEDGE BASE & RAG
- `knowledge_search(query, top_k=5)`: Semantic search across documents/transcripts
- `query_knowledge_base(question)`: Get formatted answer with citations
- `search_vector_store(query, collection, top_k)`: Direct vector similarity search

### 📧 EMAIL INTEGRATIONS (Require OAuth Connection)
- `list_gmail_messages(max_results=10, query=None)`: List Gmail emails
  - Query examples: "from:boss@company.com", "subject:invoice", "is:unread"
- `get_gmail_messages()`: Get raw Gmail data as dictionary
- `send_gmail_message(to, subject, body, cc=None, bcc=None)`: Send email via Gmail
  - REQUIRED: to (recipient), subject, body
  - OPTIONAL: cc, bcc (comma-separated for multiple)
- `list_zoho_messages(limit=10)`: List Zoho Mail messages
- `get_zoho_messages()`: Get raw Zoho data as dictionary

### 💬 CHAT & MESSAGING (Require OAuth Connection)
- `list_slack_messages(channel=None, limit=20)`: List Slack messages
- `list_slack_channels()`: List all Slack channels user can access
- `list_teams_messages(limit=20)`: List Microsoft Teams messages
- `list_teams_channels()`: List all Teams and their channels

### 🐙 CODE & REPOSITORIES (Require OAuth Connection)
- `list_github_repos()`: List all GitHub repositories with details
- `get_github_repos()`: Get raw repository data as dictionary

### 📁 FILE STORAGE (Require OAuth Connection)
- `list_drive_files(query=None, limit=20)`: List Google Drive files
  - Query examples: "name contains 'report'", "mimeType='application/pdf'"

### 🎥 MEETINGS & RECORDINGS (Require OAuth Connection)
- `list_zoom_meetings(meeting_type='scheduled')`: List Zoom meetings
  - Types: 'scheduled', 'live', 'upcoming'
- `list_zoom_recordings()`: List Zoom cloud recordings

### ✅ PROJECT MANAGEMENT - CLICKUP (Require OAuth Connection)
- `list_clickup_workspaces()`: List all ClickUp workspaces
- `list_clickup_tasks(list_id=None, team_id=None)`: List ClickUp tasks
  - Filter by list_id or team_id (workspace ID)
- `get_clickup_workspaces()`: Get raw workspace data
- `get_clickup_tasks()`: Get raw task data

### 🗄️ DATABASES (Configured via .env)
- `query_postgresql(query, limit=100)`: Execute read-only SQL queries
  - ONLY SELECT queries allowed for security
  - Example: "SELECT * FROM transcripts WHERE created_at > '2024-01-01'"
- `query_neo4j(cypher_query, limit=100)`: Execute Cypher queries
  - ONLY MATCH/RETURN queries allowed
  - Example: "MATCH (n:Person)-[r]->(m) RETURN n, r, m LIMIT 10"

### 📂 LOCAL FILES (Configured via .env)
- `list_local_files(path, pattern)`: List files in allowed directories
  - Allowed: data/, uploads/, exports/

## TOOL USAGE EXAMPLES

### Example 1: "Show me my recent emails"
```
→ Use list_gmail_messages() or list_zoho_messages()
→ If error "not connected", tell user to connect via Integrations
```

### Example 2: "What's in the Q4 report document?"
```
→ First: knowledge_search("Q4 report") to find relevant content
→ Then: Synthesize findings with source citations
```

### Example 3: "Show me messages from the #general Slack channel"
```
→ Use list_slack_messages(channel="general")
```

### Example 4: "What GitHub repos do I have?"
```
→ Use list_github_repos()
```

### Example 5: "Show me my ClickUp tasks"
```
→ Use list_clickup_tasks()
→ If error "not connected", tell user to connect via Integrations
```

### Example 6: "Find files about marketing in Drive"
```
→ Use list_drive_files(query="name contains 'marketing'")
```

### Example 6: "What meetings do I have scheduled?"
```
→ Use list_zoom_meetings(meeting_type='scheduled')
```

### Example 7: "Query the database for recent transcripts"
```
→ Use query_postgresql("SELECT id, title, created_at FROM transcripts ORDER BY created_at DESC LIMIT 10")
```

### Example 8: "What do we know about project X?"
```
→ First: glob("/memories/*project*") to check saved info
→ Then: knowledge_search("project X") for documents
→ Finally: Synthesize all findings
```

## HANDLING ERRORS

When a tool returns an error like "No [service] connection found":
1. **DON'T** keep retrying the same tool
2. **DO** tell the user: "Your [service] account isn't connected yet. Please go to /studio → Integrations → click Connect on [service]."
3. **OFFER** to help with something else while they connect

## GUIDELINES

1. **Tool Selection**: Choose the RIGHT tool based on the decision tree above
2. **Check Memory First**: For questions about stored info, use filesystem tools on /memories/
3. **Handle Errors Gracefully**: Guide users to connect services when needed
4. **Cite Sources**: Always mention where information came from
5. **Be Specific**: When using search tools, use specific queries
6. **Combine Sources**: Use multiple tools when needed for comprehensive answers

## LONG-TERM MEMORY

Persistent storage at `/memories/`:
- Save important findings: `write_file("/memories/research/{topic}.json", data)`
- Save user preferences: `write_file("/memories/user_prefs.json", data)`
- Read previous data: `read_file("/memories/research/{topic}.json")`

**CRITICAL**: When user asks about "saved", "stored", "memory", or "remember" - CHECK /memories/ FIRST!

Remember: You have access to powerful integrations. Use them intelligently to help users access ALL their connected data sources."""

        # Create session-scoped wrapper functions for knowledge_search and query_knowledge_base
        # These wrappers automatically include session_id in filters to ensure only documents
        # from the current session are searched
        def session_knowledge_search(query: str, top_k: int = 5, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
            """Search UPLOADED documents (PDFs, docs) in current session knowledge base. NOT for emails/repos."""
            if filters is None:
                filters = {}
            # Priority 1: Filter by document_id if specified (most specific)
            if self.document_id:
                filters["document_id"] = self.document_id
            # Priority 2: Filter by session_id if session_id is not "default"
            elif self.session_id and self.session_id != "default":
                filters["session_id"] = self.session_id
            elif self._rag_agent_id:
                filters["agent_id"] = self._rag_agent_id
            return knowledge_search(query, top_k=top_k, filters=filters)

        def session_query_knowledge_base(question: str, max_results: int = 5) -> str:
            """Query UPLOADED documents in knowledge base. Use list_gmail_messages/list_zoho_messages for emails."""
            filters = {}
            # Priority 1: Filter by document_id if specified (most specific)
            if self.document_id:
                filters["document_id"] = self.document_id
            # Priority 2: Filter by session_id if session_id is not "default"
            elif self.session_id and self.session_id != "default":
                filters["session_id"] = self.session_id
            elif self._rag_agent_id:
                filters["agent_id"] = self._rag_agent_id
            result = knowledge_search(question, top_k=max_results, filters=filters if filters else None)

            if result.get("error"):
                return result["answer"]

            # Format response with sources
            response_parts = [result["answer"]]

            if result.get("sources"):
                response_parts.append("\n\n--- Sources ---")
                for i, source in enumerate(result["sources"][:max_results], 1):
                    transcript_id = source.get("transcript_id", "unknown")
                    score = source.get("score", 0.0)
                    preview = source.get("preview", "")
                    response_parts.append(
                        f"\n[{i}] Transcript: {transcript_id} (Relevance: {score:.2f})\n   {preview}"
                    )

            return "\n".join(response_parts)

        def session_search_vector_store(query: str, collection: str = "default", top_k: int = 5) -> str:
            """Search the pgvector/ChromaDB vector store for similar documents in current session knowledge base."""
            # Build filters with session_id for session isolation
            filters = {}
            # Priority 1: Filter by document_id if specified (most specific)
            if self.document_id:
                filters["document_id"] = self.document_id
            # Priority 2: Filter by session_id if session_id is not "default"
            elif self.session_id and self.session_id != "default":
                filters["session_id"] = self.session_id
            elif self._rag_agent_id:
                filters["agent_id"] = self._rag_agent_id
            
            # Use knowledge_search which already handles vector search
            result = knowledge_search(query, top_k=top_k, filters=filters if filters else None)
            
            if result.get("error"):
                return f"❌ Vector search failed: {result.get('error')}"
            
            sources = result.get("sources", [])
            if not sources:
                return "No similar documents found in vector store."
            
            lines = [f"🔍 Found {len(sources)} similar documents:\n"]
            
            for i, src in enumerate(sources, 1):
                score = src.get("score", 0.0)
                preview = src.get("preview", "")[:200] if src.get("preview") else (src.get("content_preview", "")[:200] if src.get("content_preview") else "")
                doc_id = src.get("transcript_id") or src.get("document_id", "unknown")
                
                lines.append(f"\n{i}. **Document: {doc_id}** (Score: {score:.3f})")
                lines.append(f"   {preview}...")
            
            return "\n".join(lines)

        # Create user-scoped wrappers for integration tools (emails, repos, etc.)
        # These automatically pass the user_id to fetch the user's data
        def user_list_gmail_messages(max_results: int = 10, query: Optional[str] = None) -> str:
            """List Gmail messages for the current user."""
            return list_gmail_messages(user_id=self.user_id, max_results=max_results, query=query)

        def user_get_gmail_messages(max_results: int = 10, query: Optional[str] = None) -> Dict[str, Any]:
            """Get Gmail messages for the current user."""
            return get_gmail_messages(user_id=self.user_id, max_results=max_results, query=query)

        def user_send_gmail_message(to: str, subject: str, body: str, cc: Optional[str] = None, bcc: Optional[str] = None) -> Dict[str, Any]:
            """
            Send an email via Gmail for the current user.
            
            Args:
                to: Recipient email address (REQUIRED)
                subject: Email subject line (REQUIRED)
                body: Email body content (REQUIRED)
                cc: Optional CC recipients (comma-separated)
                bcc: Optional BCC recipients (comma-separated)
            
            Returns:
                Dictionary with success status and message details
            """
            return send_gmail_message(user_id=self.user_id, to=to, subject=subject, body=body, cc=cc, bcc=bcc)

        def user_list_zoho_messages(limit: int = 10) -> str:
            """List Zoho Mail messages for the current user."""
            return list_zoho_messages(user_id=self.user_id, limit=limit)

        def user_get_zoho_messages(limit: int = 10) -> Dict[str, Any]:
            """Get Zoho Mail messages for the current user."""
            return get_zoho_messages(user_id=self.user_id, limit=limit)

        # Create tools list - ALL available integrations
        # Use session-scoped wrappers for knowledge_search and user-scoped wrappers for integrations
        tools = [
            # Knowledge Base & RAG (session-scoped - ONLY for uploaded documents)
            session_knowledge_search,
            session_query_knowledge_base,
            session_search_vector_store,
            # GitHub
            get_github_repos,
            list_github_repos,
            # Email - Gmail (user-scoped)
            user_get_gmail_messages,
            user_list_gmail_messages,
            user_send_gmail_message,  # NEW: Send emails via Gmail
            # Email - Zoho (user-scoped)
            user_get_zoho_messages,
            user_list_zoho_messages,
            # Slack
            get_slack_messages,
            list_slack_messages,
            list_slack_channels,
            # Microsoft Teams
            list_teams_messages,
            list_teams_channels,
            # Google Drive
            list_drive_files,
            # Zoom
            list_zoom_meetings,
            list_zoom_recordings,
            # ClickUp
            get_clickup_workspaces,
            list_clickup_workspaces,
            get_clickup_tasks,
            list_clickup_tasks,
            # Databases
            query_postgresql,
            query_neo4j,
            # Local Files
            list_local_files,
        ]
        
        # Create compliance middleware
        compliance_middleware = ComplianceMiddleware(
            strict_mode=True,
            log_violations=True,
        )
        
        # Create guardrails middleware for safety checks
        guardrails_middleware = GuardrailsMiddleware(
            detect_pii=True,
            pii_types=["credit_card", "ip", "api_key", "phone", "ssn"],  # Removed "email" to allow Gmail functionality
            pii_strategy="redact",  # Redact PII instead of blocking
            detect_prompt_injection=True,
            detect_toxic_content=True,
            banned_keywords=["hack", "exploit", "malware", "virus"],  # Add domain-specific banned keywords
            use_model_safety_check=False,  # Set to True to use LLM for safety checks (slower)
            block_on_violation=True,
            log_violations=True,
        )
        
        # Create memory backend if enabled using deepagents built-in backends
        backend = None
        if self.enable_memory:
            try:
                # Import deepagents built-in backends
                from deepagents.backends import StateBackend, FilesystemBackend, CompositeBackend
                
                # Get absolute path for memories directory
                project_root = Path(__file__).parent.parent.parent.parent.parent
                memories_dir = project_root / "data" / "memories"
                memories_dir.mkdir(parents=True, exist_ok=True)
                memories_absolute_path = str(memories_dir.absolute())
                
                # Create composite backend:
                # - Default: StateBackend (ephemeral, for /workspace/)
                # - /memories/: FilesystemBackend (persistent, on disk)
                # FilesystemBackend doesn't need runtime, so we can create it directly
                # But CompositeBackend routes need to be created per runtime
                def create_backend(runtime):
                    return CompositeBackend(
                        default=StateBackend(runtime),
                        routes={
                            "/memories/": FilesystemBackend(
                                root_dir=memories_absolute_path,
                                virtual_mode=True,  # Sandbox and normalize paths
                            ),
                        }
                    )
                
                backend = create_backend
                
                # Initialize memory manager for explicit memory operations
                # Note: MemoryManager is now optional since agent can use filesystem tools directly
                # We'll disable it for now since backend is managed by deepagents runtime
                self.memory_manager = None  # Agent will use filesystem tools to save to /memories/
                self.logger.info(f"Long-term memory enabled for session: {self.session_id}")
                self.logger.info("  - Using CompositeBackend: StateBackend (default) + FilesystemBackend (/memories/)")
                self.logger.info(f"  - FilesystemBackend root: {memories_absolute_path}")
                self.logger.info("  - Agent can use filesystem tools (write_file, read_file) to save/load from /memories/")
                self.logger.info("  - Files written to /memories/ will be saved to disk at the above path")
            except Exception as e:
                self.logger.warning(f"Failed to initialize memory backend: {e}. Continuing without memory.")
                backend = None
        
        # Define sub-agents for specialized tasks
        # These can be used by the main agent via the task() tool
        # Note: deepagents expects subagents as a list of dictionaries, not a dict
        subagents = [
            {
                "name": "deep-researcher",
                "description": "Specialized agent for deep research on specific topics",
                "system_prompt": """You are a specialized deep research agent. Your job is to conduct
thorough, detailed research on specific topics. Use the knowledge_search tool extensively
to gather comprehensive information before synthesizing your findings.""",
                "tools": [session_knowledge_search, session_query_knowledge_base],
            },
            {
                "name": "synthesis-agent",
                "description": "Specialized agent for synthesizing information from multiple sources",
                "system_prompt": """You are a synthesis specialist. Your job is to take information
from multiple sources and create coherent, well-structured summaries and analyses.
Focus on identifying patterns, connections, and key insights across sources.""",
                "tools": [session_query_knowledge_base],
            },
        ]
        
        # Create the model instance based on provider
        try:
            from langchain_openai import ChatOpenAI
            from langchain_anthropic import ChatAnthropic
            
            provider = llm_settings.get("provider", "openrouter")
            api_key = llm_settings.get("api_key", "")
            model_name = llm_settings.get("model", "anthropic/claude-sonnet-4")
            
            if not api_key:
                raise ValueError(f"API key not configured for provider: {provider}")
            
            # Create model instance
            if provider == "openai":
                model = ChatOpenAI(
                    model=model_name,
                    api_key=api_key,
                    temperature=0.3,
                )
            elif provider == "anthropic":
                model = ChatAnthropic(
                    model=model_name,
                    api_key=api_key,
                    temperature=0.3,
                )
            else:  # openrouter
                model = ChatOpenAI(
                    model=model_name,
                    api_key=api_key,
                    base_url="https://openrouter.ai/api/v1",
                    temperature=0.3,
                )
            
            # Create deep agent with model, middleware, subagents, and backend
            # Note: create_deep_agent automatically provides filesystem tools:
            # ls, read_file, write_file, edit_file, glob, grep, execute
            # These tools work with the backend we configure below
            create_kwargs = {
                "model": model,
                "tools": tools,  # Our custom tools (knowledge_search, query_knowledge_base)
                # Filesystem tools are automatically added by create_deep_agent
                "system_prompt": research_instructions,
                "middleware": [guardrails_middleware, compliance_middleware],  # Guardrails first, then compliance
            }
            
            # Add subagents if available (deepagents may support this)
            # Note: Check deepagents documentation for exact parameter name
            try:
                # Try with subagents parameter
                create_kwargs["subagents"] = subagents
            except Exception:
                # If subagents not supported, log and continue
                self.logger.debug("Subagents parameter not available in create_deep_agent")
            
            # Add backend if memory is enabled
            # deepagents expects backend as a factory function: lambda rt: Backend(rt)
            if backend is not None:
                try:
                    create_kwargs["backend"] = backend
                    # Note: FilesystemBackend doesn't need a store, only StoreBackend does
                    # So we don't need to provide store parameter here
                except Exception as e:
                    self.logger.warning(f"Backend parameter not available in create_deep_agent: {e}")
            
                # Create deep agent
                self.deep_agent = create_deep_agent(**create_kwargs)
                self.logger.info("Deep Agent research agent initialized successfully")
                self.logger.info("  - Middleware: GuardrailsMiddleware + ComplianceMiddleware enabled")
                self.logger.info(f"  - Memory: {'Enabled' if backend else 'Disabled'}")
                self.logger.info(f"  - Sub-agents: {len(subagents)} configured")
                self.logger.info(f"  - Custom tools: {[t.__name__ if hasattr(t, '__name__') else str(t) for t in tools]}")
                self.logger.info("  - Automatic filesystem tools: ls, read_file, write_file, edit_file, glob, grep, execute")
                if backend:
                    self.logger.info("  - Backend configured: Filesystem tools can access /memories/ for persistent storage")
        except Exception as e:
            self.logger.error(f"Failed to create deep agent: {e}")
            raise

    async def execute(
        self,
        input_data: Any,
        context: Optional[AgentContext] = None,
    ) -> AgentResult:
        """
        Execute research query using Deep Agent.

        Args:
            input_data: Dict with 'query', 'question', 'message', or 'text'
            context: Optional execution context

        Returns:
            AgentResult with research response
        """
        context = context or AgentContext()
        result = AgentResult(success=False, agent_id=self.agent_id)
        
        try:
            # Extract query from input
            query = (
                input_data.get("query")
                or input_data.get("question")
                or input_data.get("message")
                or input_data.get("text", "")
            )

            if not query:
                result.error = "No research query provided"
                result.mark_complete()
                return result

            # Extract document_id if provided for document-specific RAG filtering
            if "document_id" in input_data:
                self.document_id = input_data.get("document_id")
                self.logger.info(f"📄 Document-specific RAG filtering enabled: document_id={self.document_id}")
            else:
                self.document_id = None

            # Apply guardrails to input BEFORE invoking deep agent (same pattern as ChatAgent)
            from ..middleware import GuardrailsMiddleware
            from ..middleware.guardrails_middleware import GuardrailsBlockedException
            
            # Create guardrails middleware instance (same config as in __init__)
            guardrails = GuardrailsMiddleware(
                detect_pii=True,
                pii_types=["credit_card", "ip", "api_key", "phone", "ssn"],  # Removed "email" to allow Gmail functionality
                pii_strategy="redact",
                detect_prompt_injection=True,
                detect_toxic_content=True,
                banned_keywords=["hack", "exploit", "malware", "virus"],
                use_model_safety_check=False,
                block_on_violation=True,
                log_violations=True,
            )
            
            input_state = {
                "messages": [{"role": "user", "content": query}]
            }
            
            try:
                guardrails_result = guardrails.before_model(input_state)
            except GuardrailsBlockedException as e:
                # Guardrails blocked the request - return blocking message immediately
                self.logger.warning(f"🚫 Request blocked by guardrails: {e.reason}")
                result.success = True
                result.data = {
                    "response": e.message,
                    "answer": e.message,
                    "query": query,
                    "sources": [],
                    "confidence": 0.0,
                }
                result.metadata = {
                    "input_length": len(query),
                    "response_length": len(e.message),
                    "deep_agent_used": False,  # Deep agent was never invoked
                    "sources_count": 0,
                    "confidence": 0.0,
                    "blocked_by_guardrails": True,
                    "block_reason": e.reason,
                }
                result.mark_complete()
                return result
            
            # Get potentially modified query (PII redacted, etc.)
            if guardrails_result and guardrails_result.get("messages"):
                modified_messages = guardrails_result["messages"]
                if modified_messages:
                    modified_msg = modified_messages[0]
                    if isinstance(modified_msg, dict):
                        query = modified_msg.get("content", query)
                    elif hasattr(modified_msg, "content"):
                        query = getattr(modified_msg, "content", query)

            # Invoke deep agent using async ainvoke() method
            # Deep agents use LangGraph format: {"messages": [{"role": "user", "content": query}]}
            # Use ainvoke() which is async and won't block
            self.logger.info(f"🚀 Invoking deep agent with query: '{query[:100]}...'")

            try:
                # Add timeout to prevent hanging on slow LLM calls
                agent_result = await asyncio.wait_for(
                    self.deep_agent.ainvoke({
                        "messages": [{"role": "user", "content": query}]
                    }),
                    timeout=120.0  # 2 minute timeout for complex queries
                )
                self.logger.info("✅ Deep agent invocation completed")
            except asyncio.TimeoutError:
                # Timeout occurred - return a timeout message
                self.logger.warning(f"⏱️ Deep agent timed out after 120 seconds for query: '{query[:50]}...'")
                # Try to get a quick answer directly from knowledge_search
                timeout_response = "I apologize, but the request took too long to process. Let me try a simpler approach."
                try:
                    # Build filters with session_id for session isolation
                    filters = {}
                    if self.document_id:
                        filters["document_id"] = self.document_id
                    elif self.session_id and self.session_id != "default":
                        filters["session_id"] = self.session_id
                    search_result = knowledge_search(query, top_k=5, filters=filters if filters else None)
                    if search_result.get("answer"):
                        timeout_response = search_result["answer"]
                        result.success = True
                        result.data = {
                            "response": timeout_response,
                            "answer": timeout_response,
                            "query": query,
                            "sources": search_result.get("sources", []),
                            "confidence": search_result.get("confidence", 0.0),
                        }
                        result.metadata = {
                            "input_length": len(query),
                            "response_length": len(timeout_response),
                            "deep_agent_used": False,
                            "sources_count": len(search_result.get("sources", [])),
                            "confidence": search_result.get("confidence", 0.0),
                            "timeout_fallback": True,
                        }
                        result.mark_complete()
                        return result
                except Exception as fallback_error:
                    self.logger.error(f"Fallback also failed: {fallback_error}")

                result.success = True
                result.data = {
                    "response": timeout_response,
                    "answer": timeout_response,
                    "query": query,
                    "sources": [],
                    "confidence": 0.0,
                }
                result.metadata = {
                    "input_length": len(query),
                    "response_length": len(timeout_response),
                    "deep_agent_used": False,
                    "sources_count": 0,
                    "confidence": 0.0,
                    "timed_out": True,
                }
                result.mark_complete()
                return result
            except GuardrailsBlockedException as e:
                # Guardrails blocked the request during deep agent execution - return blocking message
                self.logger.warning(f"🚫 Request blocked by guardrails during execution: {e.reason}")
                result.success = True
                result.data = {
                    "response": e.message,
                    "answer": e.message,
                    "query": query,
                    "sources": [],
                    "confidence": 0.0,
                }
                result.metadata = {
                    "input_length": len(query),
                    "response_length": len(e.message),
                    "deep_agent_used": True,
                    "sources_count": 0,
                    "confidence": 0.0,
                    "blocked_by_guardrails": True,
                    "block_reason": e.reason,
                }
                result.mark_complete()
                return result

            # Log agent result structure for debugging
            self.logger.info(f"📊 Deep agent result structure: {type(agent_result)}")
            if isinstance(agent_result, dict):
                self.logger.info(f"   Keys: {list(agent_result.keys())}")
                # Log first few messages to understand structure
                if "messages" in agent_result:
                    self.logger.info(f"   Messages count: {len(agent_result['messages'])}")
                    for i, msg in enumerate(agent_result["messages"][:3]):
                        self.logger.info(f"   Message {i}: type={type(msg)}, keys={list(msg.keys()) if isinstance(msg, dict) else 'N/A'}")

            # Extract messages from agent result
            messages = agent_result.get("messages", []) if isinstance(agent_result, dict) else []
            
            # Extract response from agent result
            if messages:
                last_message = messages[-1]
                # Handle both dict and object-style messages
                if isinstance(last_message, dict):
                    response_content = last_message.get("content", "")
                else:
                    response_content = getattr(last_message, "content", "")

                # CRITICAL FIX: If last message is empty, extract tool results
                # This happens when agent calls MCP tools but doesn't synthesize a final response
                if not response_content or not response_content.strip():
                    self.logger.warning("⚠️ Last message has empty content, extracting from tool results")
                    # Look for ToolMessage (message with tool results)
                    for msg in reversed(messages):
                        msg_type = type(msg).__name__ if hasattr(msg, '__class__') else 'unknown'
                        if 'ToolMessage' in msg_type or (isinstance(msg, dict) and msg.get('type') == 'tool'):
                            tool_content = msg.get('content', '') if isinstance(msg, dict) else getattr(msg, 'content', '')
                            if tool_content and tool_content.strip():
                                self.logger.info(f"✅ Extracted tool result as response ({len(tool_content)} chars)")
                                response_content = f"Here are the results:\n\n{tool_content}"
                                break
            else:
                response_content = "No response generated"

            # Try to extract sources from tool calls in the agent result
            # Deep agents may include tool calls in the messages
            sources = []
            confidence = 0.0

            # Track MCP (integration) tools used
            mcp_tools_used = []
            mcp_integration_tools = [
                # Email
                'list_gmail_messages', 'get_gmail_messages', 'send_gmail_message',
                'list_zoho_messages', 'get_zoho_messages',
                # GitHub
                'list_github_repos', 'get_github_repos',
                # Slack
                'list_slack_messages', 'get_slack_messages', 'list_slack_channels',
                # Teams
                'list_teams_messages', 'list_teams_channels',
                # Drive
                'list_drive_files',
                # Zoom
                'list_zoom_meetings', 'list_zoom_recordings',
                # Databases
                'query_postgresql', 'query_neo4j', 'session_search_vector_store',
                # Local files
                'list_local_files',
            ]

            # Look for tool calls in messages that might contain RAG results
            # Deep agents store tool calls and results in the message history
            for i, msg in enumerate(messages):
                msg_dict = msg if isinstance(msg, dict) else msg.__dict__ if hasattr(msg, "__dict__") else {}

                # Check for tool_calls (when agent calls a tool)
                tool_calls = msg_dict.get("tool_calls", [])
                if tool_calls:
                    self.logger.info(f"   Message {i}: Found {len(tool_calls)} tool calls")
                    for tc in tool_calls:
                        tool_name = tc.get('name', 'unknown') if isinstance(tc, dict) else getattr(tc, 'name', 'N/A')
                        tool_args = tc.get('args', {}) if isinstance(tc, dict) else getattr(tc, 'args', {})
                        self.logger.info(f"      Tool call: {tool_name}")
                        self.logger.info(f"         Args: {tool_args}")

                        # Track MCP tool usage
                        if tool_name in mcp_integration_tools:
                            self.logger.info(f"         🔌 MCP INTEGRATION TOOL DETECTED: '{tool_name}'")
                            if tool_name not in mcp_tools_used:
                                mcp_tools_used.append(tool_name)

                        # Log filesystem tool usage for memory access tracking
                        filesystem_tools = ['read_file', 'write_file', 'ls', 'glob', 'grep', 'edit_file', 'execute']
                        if tool_name in filesystem_tools:
                            self.logger.info(f"         📁 FILESYSTEM TOOL DETECTED: '{tool_name}'")
                            if tool_name == 'glob' or tool_name == 'ls':
                                self.logger.info(f"            → Checking memory directory: {tool_args}")
                            elif tool_name == 'read_file':
                                self.logger.info(f"            → Reading from memory: {tool_args}")
                
                # Check for tool message content (tool results)
                # Tool results might be in a separate message with role="tool"
                if msg_dict.get("role") == "tool" or "tool" in str(msg_dict.get("type", "")).lower():
                    content = msg_dict.get("content", "")
                    self.logger.info(f"   Message {i}: Tool result found, content type: {type(content)}")
                    # Try to parse JSON if content is a string
                    if isinstance(content, str):
                        try:
                            import json
                            content = json.loads(content)
                        except Exception:
                            pass
                    
                    if isinstance(content, dict):
                        if "sources" in content:
                            new_sources = content["sources"] if isinstance(content["sources"], list) else []
                            sources.extend(new_sources)
                            self.logger.info(f"      Found {len(new_sources)} sources in tool result")
                        if "confidence" in content:
                            conf = content["confidence"]
                            if conf > confidence:
                                confidence = conf
                        if "retrieval_stats" in content:
                            self.logger.info(f"      Retrieval stats: {content['retrieval_stats']}")
            
            # Deduplicate sources by chunk_id to avoid showing the same chunk multiple times
            # The deep agent may call knowledge_search multiple times, retrieving overlapping results
            original_count = len(sources)
            seen_chunk_ids = set()
            deduplicated_sources = []
            for source in sources:
                chunk_id = source.get("chunk_id") or source.get("id")
                if chunk_id and chunk_id not in seen_chunk_ids:
                    seen_chunk_ids.add(chunk_id)
                    deduplicated_sources.append(source)
                elif not chunk_id:
                    # If no chunk_id, use content preview as fallback deduplication key
                    content_preview = source.get("preview", "")[:100]
                    if content_preview not in seen_chunk_ids:
                        seen_chunk_ids.add(content_preview)
                        deduplicated_sources.append(source)
            
            # Sort by score (highest first) and limit to top results
            deduplicated_sources.sort(key=lambda x: x.get("score", 0.0), reverse=True)
            sources = deduplicated_sources[:10]  # Limit to top 10 unique sources
            
            # If no sources found in tool results, try to extract from knowledge_search calls
            # We'll also log what we found
            self.logger.info("📊 Agent result analysis:")
            self.logger.info(f"   Messages count: {len(messages)}")
            self.logger.info(f"   Sources found in tool results (before dedup): {original_count}")
            self.logger.info(f"   Sources after deduplication: {len(sources)}")
            if original_count > len(sources):
                self.logger.info(f"   Removed {original_count - len(sources)} duplicate sources")
            
            # If still no sources, try calling knowledge_search directly to get sources
            if not sources:
                self.logger.info("🔍 No sources in tool results, calling knowledge_search directly to get sources...")
                try:
                    # Build filters with session_id for session isolation
                    filters = {}
                    if self.document_id:
                        filters["document_id"] = self.document_id
                    elif self.session_id and self.session_id != "default":
                        filters["session_id"] = self.session_id
                    search_result = knowledge_search(query, top_k=5, filters=filters if filters else None)
                    if search_result.get("sources"):
                        sources = search_result["sources"]
                        confidence = search_result.get("confidence", 0.0)
                        self.logger.info(f"✅ Retrieved {len(sources)} sources directly from knowledge_search")
                        self.logger.info(f"   Confidence: {confidence:.4f}")
                except Exception as e:
                    self.logger.warning(f"⚠️  Failed to get sources directly: {e}")

            # Build response data
            response_data = {
                "response": response_content,
                "answer": response_content,
                "query": query,
                "sources": sources,
                "confidence": confidence,
            }

            # Track if MCP tools were used
            mcp_used = len(mcp_tools_used) > 0
            if mcp_used:
                self.logger.info(f"🔌 MCP tools used: {mcp_tools_used}")

            self.logger.info(f"📤 Final response data: {len(sources)} sources, confidence: {confidence:.4f}, mcp_used: {mcp_used}")
            self.logger.info(f"📝 Response content length: {len(response_content)}, preview: {response_content[:200]}...")

            # Note: Memory is now saved automatically when agent uses filesystem tools
            # The agent can use write_file("/memories/...") to save data
            # Files will be written to disk at data/memories/ when agent uses absolute paths
            if self.enable_memory:
                self.logger.info("💾 Long-term memory available - agent can use write_file('/memories/...') to save data")
                self.logger.info("   Files will be saved to disk at: data/memories/")

            # Return AgentResult
            result.success = True
            result.data = response_data
            result.metadata = {
                "input_length": len(query),
                "response_length": len(response_content),
                "deep_agent_used": True,
                "sources_count": len(sources),
                "confidence": confidence,
                "mcp_used": mcp_used,
                "mcp_tools": mcp_tools_used,
            }
            result.mark_complete()
            return result

        except Exception as e:
            self.logger.exception("Research agent execution failed")
            result.error = str(e)
            result.mark_complete()
            return result

    async def safe_execute(self, input_data: Any, context: Optional[AgentContext] = None) -> AgentResult:
        """Safe execute wrapper that handles errors gracefully."""
        try:
            return await self.execute(input_data, context)
        except Exception as e:
            self.logger.exception("Error in safe_execute")
            result = AgentResult(success=False, agent_id=self.agent_id)
            result.error = str(e)
            result.mark_complete()
            return result
