# Intelligent Agent Routing Architecture

## Problem Statement

Currently, agent selection has issues:
1. **Hardcoded keywords** - Tool rejection based on keyword matching (not scalable)
2. **Wrong agent selection** - ResearchAgent chosen for all knowledge queries, even MCP
3. **No specialization** - Same agent handles documents, emails, databases, etc.
4. **Tool confusion** - Agent has 50+ tools and picks wrong ones despite instructions

## Proposed Solution: Intent-Based Agent Routing

Instead of one "smart handler" that routes to agents, create a **hierarchical routing system** with specialized agents:

```
User Query
    │
    ▼
Intent Detector (LLM-based)
    │
    ├─► general_chat ──► ChatAgent (no tools)
    │
    ├─► mcp_integration ──► MCPAgent (only MCP tools)
    │       │
    │       ├─► email_query ──► EmailAgent (Gmail + Zoho tools)
    │       ├─► code_query ──► CodeAgent (GitHub + GitLab tools)
    │       ├─► chat_query ──► MessagingAgent (Slack + Teams tools)
    │       ├─► files_query ──► FilesAgent (Drive + Dropbox tools)
    │       └─► project_query ──► ProjectAgent (ClickUp + Jira tools)
    │
    ├─► knowledge_query ──► DocumentAgent (only RAG tools)
    │       │
    │       └─► Searches uploaded documents/transcripts
    │
    ├─► database_query ──► DatabaseAgent (SQL + Cypher tools)
    │
    ├─► intelligence_query ──► IntelligenceAgent (Daily Briefing DB)
    │
    └─► analytics_query ──► AnalyticsAgent (Database + aggregations)
```

## Implementation Plan

### Phase 1: Create Specialized Agents (2 days)

#### 1.1 MCPAgent - For Live Integrations Only

```python
class MCPAgent:
    """Handles ONLY live MCP integration queries (emails, repos, messages, etc.)"""

    def __init__(self, user_id: str):
        self.user_id = user_id
        self.tools = self._get_mcp_tools()

    def _get_mcp_tools(self):
        """Returns ONLY MCP integration tools - NO knowledge_search"""
        return [
            # Email tools
            list_gmail_messages,
            list_zoho_messages,
            # GitHub tools
            list_github_repos,
            # Slack tools
            list_slack_messages,
            list_slack_channels,
            # Drive tools
            list_drive_files,
            # Zoom tools
            list_zoom_meetings,
            # ClickUp tools
            list_clickup_tasks,
        ]

    system_prompt = """You are an MCP Integration Agent.
    Your ONLY job is to fetch live data from connected integrations.

    You have access to:
    - Email (Gmail, Zoho)
    - Code (GitHub, GitLab)
    - Chat (Slack, Teams)
    - Files (Drive, Dropbox)
    - Meetings (Zoom, Google Meet)
    - Projects (ClickUp, Jira)

    You DO NOT have access to:
    - Uploaded documents (use DocumentAgent)
    - Database queries (use DatabaseAgent)
    - General knowledge (use ChatAgent)

    If user asks for uploaded documents, respond:
    "I'm the MCP integration agent. For uploaded documents, please ask the document agent."
    """
```

#### 1.2 DocumentAgent - For Uploaded Documents Only

```python
class DocumentAgent:
    """Handles ONLY queries about uploaded documents"""

    def __init__(self, session_id: str):
        self.session_id = session_id
        self.tools = self._get_document_tools()

    def _get_document_tools(self):
        """Returns ONLY document search tools"""
        return [
            knowledge_search,      # RAG search
            search_vector_store,   # Vector similarity
        ]

    system_prompt = """You are a Document Research Agent.
    Your ONLY job is to search through documents that were uploaded to the knowledge base.

    You have access to:
    - Uploaded PDFs, Word docs, text files
    - Meeting transcripts stored in knowledge base
    - Research papers and reports

    You DO NOT have access to:
    - Live emails (use MCPAgent)
    - GitHub repos (use MCPAgent)
    - Real-time data (use MCPAgent)

    If user asks for live data, respond:
    "I'm the document agent. For live emails/repos/data, please ask the MCP agent."
    """
```

#### 1.3 EmailAgent (Specialized MCP)

```python
class EmailAgent(MCPAgent):
    """Specialized agent for email queries ONLY"""

    def _get_mcp_tools(self):
        """Returns ONLY email-related tools"""
        return [
            list_gmail_messages,
            get_gmail_messages,
            list_zoho_messages,
            get_zoho_messages,
        ]

    system_prompt = """You are an Email Agent.
    Your ONLY job is to fetch and search emails from Gmail and Zoho.

    Examples:
    - "Show me my last 5 emails" → list_gmail_messages(max_results=5)
    - "Emails from boss@company.com" → list_gmail_messages(query="from:boss@company.com")
    - "Unread Zoho emails" → list_zoho_messages(limit=10)

    You DO NOT have access to:
    - Uploaded documents
    - GitHub repos
    - Slack messages

    Focus ONLY on email-related queries.
    """
```

### Phase 2: Intelligent Intent Detection (1 day)

#### 2.1 Enhanced Intent Detector

```python
class IntentDetector:
    """LLM-based intent detection with confidence scoring"""

    async def detect_intent(self, query: str) -> Tuple[IntentType, float, Dict]:
        """
        Detect query intent using LLM with structured output.

        Returns:
            (intent, confidence, metadata)

        Metadata includes:
            - integration_type: "email", "github", "slack", etc.
            - query_type: "list", "search", "filter"
            - requires_auth: True/False
        """
        prompt = f"""Analyze this user query and determine the intent:

        Query: "{query}"

        Possible intents:
        1. mcp_email: User wants live emails from Gmail/Zoho
        2. mcp_code: User wants GitHub repos or code
        3. mcp_chat: User wants Slack/Teams messages
        4. mcp_files: User wants Google Drive files
        5. mcp_projects: User wants ClickUp/Jira tasks
        6. knowledge_base: User wants uploaded documents/transcripts
        7. database: User wants to query database
        8. general_chat: General conversation, no tools needed

        Examples:
        - "show my last 5 emails" → mcp_email, 0.95
        - "list my github repos" → mcp_code, 0.95
        - "what's in the Q4 report?" → knowledge_base, 0.90
        - "query users table" → database, 0.95
        - "hello" → general_chat, 0.95

        Return JSON:
        {{
            "intent": "mcp_email",
            "confidence": 0.95,
            "metadata": {{
                "integration_type": "email",
                "service": "gmail|zoho",
                "action": "list|search|filter"
            }}
        }}
        """

        # Use LLM with structured output
        result = await llm.ainvoke(prompt)
        return (result.intent, result.confidence, result.metadata)
```

#### 2.2 Agent Selector

```python
class AgentSelector:
    """Routes queries to the appropriate specialized agent"""

    def __init__(self):
        self.intent_detector = IntentDetector()
        self.agents = {
            "mcp_email": EmailAgent,
            "mcp_code": CodeAgent,
            "mcp_chat": MessagingAgent,
            "mcp_files": FilesAgent,
            "mcp_projects": ProjectAgent,
            "knowledge_base": DocumentAgent,
            "database": DatabaseAgent,
            "general_chat": ChatAgent,
        }

    async def select_agent(self, query: str, user_id: str, session_id: str):
        """Select the best agent for this query"""

        # Detect intent
        intent, confidence, metadata = await self.intent_detector.detect_intent(query)

        # Log selection
        logger.info(f"Intent: {intent} (confidence: {confidence:.2f})")
        logger.info(f"Metadata: {metadata}")

        # Select agent class
        agent_class = self.agents.get(intent, ChatAgent)

        # Instantiate with appropriate params
        if intent.startswith("mcp_"):
            agent = agent_class(user_id=user_id)
        elif intent == "knowledge_base":
            agent = agent_class(session_id=session_id)
        elif intent == "database":
            agent = agent_class(session_id=session_id)
        else:
            agent = agent_class()

        return agent, intent, confidence
```

### Phase 3: Smart Handler Integration (1 day)

#### 3.1 Updated Smart Handler

```python
async def process_smart_message(message: ChatMessage, websocket):
    """Process message using intelligent agent routing"""

    # Create agent selector
    selector = AgentSelector()

    # Select the best agent
    agent, intent, confidence = await selector.select_agent(
        query=message.content,
        user_id=message.user_id,
        session_id=message.session_id
    )

    # Log routing decision
    logger.info(f"🎯 Routing to: {agent.__class__.__name__}")
    logger.info(f"📊 Intent: {intent} (confidence: {confidence:.2f})")

    # Send status update to UI
    await send_status_update(websocket, message.session_id, "processing", {
        "agent": agent.__class__.__name__,
        "intent": intent,
        "confidence": confidence
    })

    # Execute with selected agent
    try:
        response = await agent.execute(message)
        response.metadata["agent_used"] = agent.__class__.__name__
        response.metadata["intent"] = intent
        response.metadata["confidence"] = confidence
        return response
    except Exception as e:
        logger.error(f"Agent execution failed: {e}")
        # Fallback to general chat agent
        fallback_agent = ChatAgent()
        return await fallback_agent.execute(message)
```

## Benefits of This Architecture

### 1. **Clear Separation of Concerns**
- Each agent has ONE responsibility
- No tool confusion - agent only has relevant tools
- Easier to debug and maintain

### 2. **Better Tool Selection**
- MCPAgent ONLY has MCP tools (no knowledge_search)
- DocumentAgent ONLY has RAG tools (no email tools)
- Agent can't pick wrong tool because wrong tools aren't available

### 3. **Intelligent Routing**
- LLM-based intent detection (not keywords)
- Confidence scoring for fallback logic
- Metadata extraction for fine-grained routing

### 4. **Scalability**
- Easy to add new agents (YouTubeAgent, TwitterAgent, etc.)
- Easy to add new integrations to existing agents
- No hardcoded keyword lists

### 5. **User Experience**
- Faster responses (agent has fewer tools to consider)
- More accurate results (specialist agents)
- Better error messages (agent knows its domain)

## Migration Path

### Step 1: Create Base Agent Classes (Day 1)
- BaseAgent with common interface
- MCPAgent for all integrations
- DocumentAgent for RAG queries

### Step 2: Create Specialized MCP Agents (Day 2)
- EmailAgent (Gmail + Zoho)
- CodeAgent (GitHub + GitLab)
- MessagingAgent (Slack + Teams)
- FilesAgent (Drive + Dropbox)
- ProjectAgent (ClickUp + Jira)

### Step 3: Implement Intent Detection (Day 3)
- IntentDetector with LLM
- Confidence scoring
- Metadata extraction

### Step 4: Update Smart Handler (Day 4)
- AgentSelector integration
- Routing logic
- Fallback handling

### Step 5: Testing & Refinement (Day 5)
- Test each agent independently
- Test intent detection accuracy
- Tune confidence thresholds
- Add telemetry

## Example Queries & Expected Routing

| Query | Intent | Agent | Tools Available |
|-------|--------|-------|-----------------|
| "show my last 5 emails" | mcp_email | EmailAgent | list_gmail, list_zoho |
| "list my github repos" | mcp_code | CodeAgent | list_github_repos |
| "what's in Q4 report?" | knowledge_base | DocumentAgent | knowledge_search |
| "query users table" | database | DatabaseAgent | query_postgresql |
| "hello" | general_chat | ChatAgent | None |

## Configuration

### Agent Registry (agents.yaml)

```yaml
agents:
  email:
    class: EmailAgent
    tools:
      - list_gmail_messages
      - list_zoho_messages
    triggers:
      - "email"
      - "mail"
      - "inbox"
      - "gmail"
      - "zoho"

  code:
    class: CodeAgent
    tools:
      - list_github_repos
      - list_gitlab_projects
    triggers:
      - "github"
      - "repo"
      - "repository"
      - "code"

  documents:
    class: DocumentAgent
    tools:
      - knowledge_search
      - search_vector_store
    triggers:
      - "document"
      - "pdf"
      - "transcript"
      - "report"
```

### Intent Detection Prompt Template

```python
INTENT_DETECTION_PROMPT = """You are an expert at routing user queries to the right agent.

Available agents:
{agent_descriptions}

User query: "{query}"

Analyze the query and determine:
1. Which agent should handle this?
2. How confident are you (0.0-1.0)?
3. What metadata is relevant?

Return structured JSON.
"""
```

## Future Enhancements

1. **Multi-Agent Collaboration**
   - Query requires both email and documents
   - EmailAgent fetches emails, DocumentAgent searches attachments

2. **Agent Chaining**
   - "Summarize emails about project X from uploaded docs"
   - EmailAgent → filter → DocumentAgent → summarize

3. **Learning & Optimization**
   - Track which agent selections lead to success
   - Adjust routing based on user feedback
   - A/B test different routing strategies

4. **Adaptive Confidence Thresholds**
   - Lower threshold for high-value users
   - Higher threshold for ambiguous queries
   - Context-aware thresholds

5. **Agent Performance Monitoring**
   - Track response time by agent
   - Track success rate by agent
   - Alert if agent failing frequently

## Implementation Priority

1. ✅ **CRITICAL**: Create EmailAgent (fixes current Zoho issue)
2. ✅ **HIGH**: Create DocumentAgent (separates RAG from MCP)
3. ⬜ **MEDIUM**: Create other MCP agents (code, chat, files)
4. ⬜ **MEDIUM**: Implement intent detection
5. ⬜ **LOW**: Agent chaining and collaboration

## Estimated Effort

- Total: 5-7 days
- Phase 1 (Agents): 2 days
- Phase 2 (Intent): 1 day
- Phase 3 (Integration): 1 day
- Phase 4 (Testing): 1-2 days
- Phase 5 (Refinement): ongoing

## Success Metrics

- ✅ Email queries go to EmailAgent 95%+ of time
- ✅ Document queries go to DocumentAgent 95%+ of time
- ✅ Response time < 3 seconds for MCP queries
- ✅ Tool selection accuracy > 90%
- ✅ User satisfaction rating > 4.5/5
