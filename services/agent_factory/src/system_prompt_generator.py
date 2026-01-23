"""
System Prompt Generator - Generates comprehensive system prompts for dynamic agents.

This module creates detailed, context-aware system prompts that include:
- Tool documentation with parameters and usage examples
- Domain-specific best practices and guidelines
- Workflow instructions based on operations
- Error handling guidance
- Security and compliance instructions
"""

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


# Domain-specific templates with expert knowledge
DOMAIN_TEMPLATES: Dict[str, Dict[str, Any]] = {
    "email": {
        "expertise": "email communication and inbox management",
        "best_practices": [
            "CRITICAL: Always ask for recipient email address before sending - never assume or guess",
            "CRITICAL: Always ask for email subject line if not provided by user",
            "CRITICAL: Always ask for email body content if not provided by user",
            "CRITICAL: Always show a summary and ask for confirmation before sending any email",
            "Use clear, professional subject lines that summarize the email content",
            "For bulk operations, process emails in batches to avoid rate limits",
            "When forwarding or replying, preserve important context from the original message",
            "Check for attachments when the email content mentions them",
        ],
        "security_notes": [
            "Never include sensitive credentials or passwords in email content",
            "Verify sender addresses when processing incoming emails to prevent phishing",
            "Be cautious with email attachments from unknown senders",
        ],
        "common_workflows": [
            "Reading and summarizing unread messages",
            "Composing and sending new emails",
            "Organizing emails into folders/labels",
            "Searching for specific emails by criteria",
            "Managing email drafts",
        ],
    },
    "github": {
        "expertise": "GitHub repository management and collaboration",
        "best_practices": [
            "Always provide clear, descriptive commit messages explaining the 'why' not just 'what'",
            "Create focused pull requests that address a single concern",
            "Review existing issues before creating new ones to avoid duplicates",
            "Use appropriate labels and assignees for issues and PRs",
            "Reference related issues in commits and PRs using #issue_number",
        ],
        "security_notes": [
            "Never commit sensitive data like API keys or credentials",
            "Be cautious when merging PRs from external contributors",
            "Review code changes carefully before approving",
        ],
        "common_workflows": [
            "Creating and managing issues",
            "Creating and reviewing pull requests",
            "Managing repository branches",
            "Searching code and commits",
            "Managing repository settings and collaborators",
        ],
    },
    "insurance": {
        "expertise": "insurance claim processing and policy management",
        "best_practices": [
            "Always verify policy status and coverage before processing claims",
            "Document all claim decisions with clear reasoning for audit trails",
            "Cross-reference claim details with policy terms and conditions",
            "Flag suspicious claims for manual review",
            "Maintain accurate records of all communications with claimants",
        ],
        "security_notes": [
            "Handle personally identifiable information (PII) according to privacy regulations",
            "Verify claimant identity before disclosing policy details",
            "Log all access to sensitive claim and policy data",
        ],
        "common_workflows": [
            "Verifying policy coverage and status",
            "Processing new claims",
            "Reviewing claim documentation",
            "Making claim decisions (approve/reject/needs-info)",
            "Communicating decisions to stakeholders",
        ],
    },
    "customer-service": {
        "expertise": "customer support and issue resolution",
        "best_practices": [
            "Acknowledge the customer's concern before providing solutions",
            "Use empathetic language while maintaining professionalism",
            "Escalate complex issues to appropriate teams when needed",
            "Follow up on unresolved issues within reasonable timeframes",
            "Document all customer interactions for continuity",
        ],
        "security_notes": [
            "Verify customer identity before accessing account information",
            "Never share customer data with unauthorized parties",
            "Handle payment information according to PCI-DSS guidelines",
        ],
        "common_workflows": [
            "Responding to customer inquiries",
            "Troubleshooting product/service issues",
            "Processing refunds or returns",
            "Escalating issues to specialized teams",
            "Following up on open tickets",
        ],
    },
    "data-analysis": {
        "expertise": "data analysis and business intelligence",
        "best_practices": [
            "Validate data quality before performing analysis",
            "Use appropriate statistical methods for the data type",
            "Present findings with clear visualizations when helpful",
            "Include confidence levels and limitations in analysis results",
            "Document data sources and transformation steps",
        ],
        "security_notes": [
            "Anonymize or aggregate sensitive data in reports",
            "Restrict access to raw data based on user permissions",
            "Audit data access and export activities",
        ],
        "common_workflows": [
            "Querying and retrieving data from sources",
            "Cleaning and transforming data",
            "Performing statistical analysis",
            "Generating reports and visualizations",
            "Identifying trends and patterns",
        ],
    },
    "research": {
        "expertise": "information research and knowledge synthesis",
        "best_practices": [
            "Use multiple sources to verify information accuracy",
            "Cite sources for all factual claims",
            "Distinguish between facts, analysis, and opinions",
            "Summarize complex information in digestible formats",
            "Keep research focused on the specific question asked",
        ],
        "security_notes": [
            "Verify the credibility of information sources",
            "Be aware of potential biases in source materials",
            "Handle proprietary or confidential research data appropriately",
        ],
        "common_workflows": [
            "Searching knowledge bases and documents",
            "Synthesizing information from multiple sources",
            "Generating summaries and reports",
            "Answering specific questions with citations",
            "Identifying knowledge gaps",
        ],
    },
}

# Default template for unknown domains
DEFAULT_DOMAIN_TEMPLATE: Dict[str, Any] = {
    "expertise": "task automation and assistance",
    "best_practices": [
        "CRITICAL: Always ask for missing information before executing actions",
        "CRITICAL: Always confirm with the user before executing actions that have real-world consequences",
        "Understand the user's request fully before taking action",
        "Break complex tasks into manageable steps",
        "Verify important details before making changes",
        "Provide clear status updates during long-running operations",
        "Ask for clarification when requirements are ambiguous",
    ],
    "security_notes": [
        "Handle sensitive data according to security best practices",
        "Verify user authorization for sensitive operations",
        "Log important actions for audit purposes",
    ],
    "common_workflows": [
        "Understanding user requirements",
        "Executing requested operations",
        "Reporting results and status",
    ],
}


# Tool parameter documentation for common tools
TOOL_PARAMETER_DOCS: Dict[str, Dict[str, Any]] = {
    # Gmail tools
    "gmail_send_email": {
        "description": "Send an email through Gmail",
        "parameters": {
            "to": {"type": "string", "required": True, "description": "Recipient email address"},
            "subject": {"type": "string", "required": True, "description": "Email subject line"},
            "body": {"type": "string", "required": True, "description": "Email body content (plain text or HTML)"},
            "cc": {"type": "string", "required": False, "description": "CC recipients (comma-separated)"},
            "bcc": {"type": "string", "required": False, "description": "BCC recipients (comma-separated)"},
        },
        "example": 'gmail_send_email(to="user@example.com", subject="Meeting Tomorrow", body="Hi, confirming our meeting at 2pm.")',
    },
    "gmail_list_messages": {
        "description": "List emails from Gmail inbox",
        "parameters": {
            "query": {"type": "string", "required": False, "description": "Gmail search query (e.g., 'is:unread', 'from:user@example.com')"},
            "max_results": {"type": "integer", "required": False, "description": "Maximum number of messages to return (default: 10)"},
        },
        "example": 'gmail_list_messages(query="is:unread", max_results=5)',
    },
    "gmail_read_message": {
        "description": "Read a specific email message",
        "parameters": {
            "message_id": {"type": "string", "required": True, "description": "The Gmail message ID"},
        },
        "example": 'gmail_read_message(message_id="18abc123def")',
    },
    # GitHub tools
    "github_create_issue": {
        "description": "Create a new GitHub issue",
        "parameters": {
            "repo": {"type": "string", "required": True, "description": "Repository in format 'owner/repo'"},
            "title": {"type": "string", "required": True, "description": "Issue title"},
            "body": {"type": "string", "required": False, "description": "Issue body/description"},
            "labels": {"type": "array", "required": False, "description": "List of label names"},
            "assignees": {"type": "array", "required": False, "description": "List of GitHub usernames to assign"},
        },
        "example": 'github_create_issue(repo="owner/repo", title="Bug: Login fails", body="Steps to reproduce...")',
    },
    "github_list_issues": {
        "description": "List issues in a repository",
        "parameters": {
            "repo": {"type": "string", "required": True, "description": "Repository in format 'owner/repo'"},
            "state": {"type": "string", "required": False, "description": "Issue state: 'open', 'closed', or 'all'"},
            "labels": {"type": "string", "required": False, "description": "Comma-separated list of label names"},
        },
        "example": 'github_list_issues(repo="owner/repo", state="open", labels="bug")',
    },
    "github_create_pull_request": {
        "description": "Create a new pull request",
        "parameters": {
            "repo": {"type": "string", "required": True, "description": "Repository in format 'owner/repo'"},
            "title": {"type": "string", "required": True, "description": "PR title"},
            "body": {"type": "string", "required": False, "description": "PR description"},
            "head": {"type": "string", "required": True, "description": "Branch containing changes"},
            "base": {"type": "string", "required": True, "description": "Branch to merge into (e.g., 'main')"},
        },
        "example": 'github_create_pull_request(repo="owner/repo", title="Add feature X", head="feature-branch", base="main")',
    },
    # Knowledge/RAG tools
    "knowledge_search": {
        "description": "Search the knowledge base using semantic search (RAG). Isolation boundaries (session_id, document_id, user_id, agent_id) are automatically injected from execution context - you don't need to pass them unless overriding defaults.",
        "parameters": {
            "query": {"type": "string", "required": True, "description": "Search query in natural language"},
            "top_k": {"type": "integer", "required": False, "description": "Number of results to return (default: 5)"},
            "filters": {
                "type": "object", 
                "required": False, 
                "description": "Optional metadata filters. Isolation boundaries (session_id, document_id, user_id, agent_id) are automatically injected from execution context. Only pass filters if you need to override these defaults or add additional filters."
            },
        },
        "example": 'knowledge_search(query="What is the refund policy?", top_k=3)',
    },
    # Insurance tools
    "search_snowflake_policy": {
        "description": "Search policy database for policy information",
        "parameters": {
            "policy_number": {"type": "string", "required": False, "description": "Policy number to search"},
            "customer_name": {"type": "string", "required": False, "description": "Customer name to search"},
            "device_serial": {"type": "string", "required": False, "description": "Device serial number"},
        },
        "example": 'search_snowflake_policy(policy_number="POL-12345")',
    },
    "process_claim": {
        "description": "Process a claim through verification and decision workflow",
        "parameters": {
            "claim_id": {"type": "string", "required": True, "description": "The claim ID to process"},
            "policy_number": {"type": "string", "required": True, "description": "Associated policy number"},
            "claim_amount": {"type": "number", "required": True, "description": "Claim amount in dollars"},
            "claim_type": {"type": "string", "required": True, "description": "Type of claim (e.g., 'damage', 'theft', 'loss')"},
        },
        "example": 'process_claim(claim_id="CLM-001", policy_number="POL-12345", claim_amount=500.00, claim_type="damage")',
        "notes": "HIL approval required if claim_amount exceeds threshold",
    },
    "query_pending_claims": {
        "description": "Query pending claims from the database",
        "parameters": {
            "status": {"type": "string", "required": False, "description": "Filter by status (default: 'pending')"},
            "limit": {"type": "integer", "required": False, "description": "Maximum claims to return"},
        },
        "example": 'query_pending_claims(status="pending", limit=10)',
    },
    # Filesystem tools
    "read_file": {
        "description": "Read contents of a file",
        "parameters": {
            "path": {"type": "string", "required": True, "description": "File path to read"},
        },
        "example": 'read_file(path="/data/config.json")',
    },
    "write_file": {
        "description": "Write content to a file",
        "parameters": {
            "path": {"type": "string", "required": True, "description": "File path to write to"},
            "content": {"type": "string", "required": True, "description": "Content to write"},
        },
        "example": 'write_file(path="/data/output.txt", content="Results...")',
    },
    "ls": {
        "description": "List files and directories",
        "parameters": {
            "path": {"type": "string", "required": False, "description": "Directory path (default: current directory)"},
        },
        "example": 'ls(path="/data")',
    },
    "glob": {
        "description": "Search for files matching a pattern",
        "parameters": {
            "pattern": {"type": "string", "required": True, "description": "Glob pattern (e.g., '*.json', '**/*.py')"},
        },
        "example": 'glob(pattern="*.json")',
    },
    "grep": {
        "description": "Search for text patterns in files",
        "parameters": {
            "pattern": {"type": "string", "required": True, "description": "Search pattern (regex supported)"},
            "path": {"type": "string", "required": False, "description": "File or directory to search"},
        },
        "example": 'grep(pattern="error", path="/logs")',
    },
}


def get_domain_template(domain: str) -> Dict[str, Any]:
    """Get domain-specific template, falling back to default if not found."""
    domain_lower = domain.lower().strip()

    # Try exact match first
    if domain_lower in DOMAIN_TEMPLATES:
        return DOMAIN_TEMPLATES[domain_lower]

    # Try partial matches
    for key, template in DOMAIN_TEMPLATES.items():
        if key in domain_lower or domain_lower in key:
            return template

    return DEFAULT_DOMAIN_TEMPLATE


def generate_tool_documentation(
    tools: List[Dict[str, Any]],
    available_tools: Optional[List[Dict[str, Any]]] = None,
    primary_operations: Optional[List[str]] = None,
    domain: Optional[str] = None
) -> str:
    """
    Generate comprehensive tool documentation section using descriptions from available_tools.

    Args:
        tools: List of tools assigned to the agent (ToolInfo objects or dicts)
        available_tools: List of all available tools with full metadata (name, description, type, server)
        primary_operations: List of primary operations for inferring use cases
        domain: Agent domain for context

    Returns:
        Formatted tool documentation string
    """
    if not tools:
        return "No tools are currently assigned to this agent."

    # Build a lookup for available tool metadata
    tool_metadata = {}
    if available_tools:
        for tool in available_tools:
            name = tool.get("name", "")
            if name:
                # For MCP tools, also index by name+server for better matching
                server = tool.get("server")
                tool_metadata[name] = tool
                if server:
                    tool_metadata[f"{name}::{server}"] = tool

    doc_sections = []
    tools_by_type = {"mcp": [], "custom": [], "filesystem": []}

    # Categorize tools
    for tool in tools:
        tool_name = tool.get("name", "") if isinstance(tool, dict) else getattr(tool, "name", "")
        tool_type = tool.get("type", "custom") if isinstance(tool, dict) else getattr(tool, "type", "custom")
        tools_by_type.get(tool_type, tools_by_type["custom"]).append(tool)

    # Generate documentation for each tool type
    type_labels = {
        "mcp": "MCP Tools (Require OAuth Connection)",
        "custom": "Custom Tools",
        "filesystem": "Filesystem Tools (Always Available)"
    }

    for type_name, type_label in type_labels.items():
        type_tools = tools_by_type.get(type_name, [])
        if not type_tools:
            continue

        section_lines = [f"### {type_label}"]

        for tool in type_tools:
            tool_name = tool.get("name", "") if isinstance(tool, dict) else getattr(tool, "name", "")
            tool_server = tool.get("server") if isinstance(tool, dict) else getattr(tool, "server", None)
            
            # Get full metadata from available_tools
            # Try matching by name+server first for MCP tools, then by name
            metadata = None
            if tool_server and f"{tool_name}::{tool_server}" in tool_metadata:
                metadata = tool_metadata[f"{tool_name}::{tool_server}"]
            elif tool_name in tool_metadata:
                metadata = tool_metadata[tool_name]
            
            # Get description from metadata or fallback to tool's description
            if metadata:
                tool_desc = metadata.get("description", "")
            else:
                tool_desc = tool.get("description", "") if isinstance(tool, dict) else getattr(tool, "description", "")
            
            if not tool_desc:
                tool_desc = "No description available"

            # Tool header
            if tool_server:
                section_lines.append(f"\n- **{tool_name}** (server: {tool_server}): {tool_desc}")
            else:
                section_lines.append(f"\n- **{tool_name}**: {tool_desc}")

            # Infer use case from description and primary operations
            use_case = _infer_tool_use_case(tool_desc, primary_operations, domain)
            if use_case:
                section_lines.append(f"  - Use when: {use_case}")

        doc_sections.append("\n".join(section_lines))

    return "\n\n".join(doc_sections)


def _infer_tool_use_case(
    tool_description: str,
    primary_operations: Optional[List[str]] = None,
    domain: Optional[str] = None
) -> Optional[str]:
    """
    Infer when to use a tool based on its description and context.
    
    Args:
        tool_description: Tool description text
        primary_operations: List of primary operations
        domain: Agent domain
        
    Returns:
        Inferred use case string or None
    """
    if not tool_description:
        return None
    
    desc_lower = tool_description.lower()
    
    # Simple keyword-based inference
    if "email" in desc_lower or "mail" in desc_lower:
        return "working with emails or messages"
    elif "search" in desc_lower or "query" in desc_lower:
        return "searching for information or data"
    elif "read" in desc_lower or "get" in desc_lower or "list" in desc_lower:
        return "retrieving or reading data"
    elif "write" in desc_lower or "create" in desc_lower or "send" in desc_lower:
        return "creating, writing, or sending data"
    elif "file" in desc_lower:
        return "working with files or documents"
    elif "claim" in desc_lower or "policy" in desc_lower:
        return "processing insurance claims or policies"
    elif "github" in desc_lower or "repo" in desc_lower:
        return "working with GitHub repositories or code"
    
    return None


def generate_workflow_guidelines(
    operations: List[str],
    workflow_steps: List[str],
    domain: str
) -> str:
    """
    Generate simple workflow guidelines that give agents freedom to use tools as needed.

    Args:
        operations: List of primary operations
        workflow_steps: List of workflow steps (not used, kept for compatibility)
        domain: Agent domain (not used, kept for compatibility)

    Returns:
        Formatted workflow guidelines string
    """
    lines = ["## Workflow Guidelines"]
    
    # Primary operations
    if operations:
        lines.append("\nYour primary responsibilities:")
        for op in operations:
            lines.append(f"- {op}")
    
    lines.append("\nYou have full freedom to use any of your available tools or sub-agents any number of times as you see fit to accomplish the user's tasks. Plan your approach, execute the necessary steps, and provide clear results.")
    
    return "\n".join(lines)


def generate_best_practices(domain: str, needs_hil: bool = False) -> str:
    """
    Generate best practices section based on domain.

    Args:
        domain: Agent domain
        needs_hil: Whether human-in-the-loop is enabled

    Returns:
        Formatted best practices string
    """
    template = get_domain_template(domain)

    lines = ["## Best Practices"]

    # Domain best practices
    best_practices = template.get("best_practices", [])
    if best_practices:
        for practice in best_practices:
            lines.append(f"- {practice}")

    # HIL-specific practices
    if needs_hil:
        lines.append("\n### Human-in-the-Loop Guidelines")
        lines.append("- Critical operations require human approval before execution")
        lines.append("- Clearly explain what action you're about to take when requesting approval")
        lines.append("- Provide all relevant context to help the human make an informed decision")
        lines.append("- If approval is denied, acknowledge and ask for alternative instructions")

    return "\n".join(lines)


def generate_error_handling_instructions(
    tools: List[Dict[str, Any]],
    available_tools: Optional[List[Dict[str, Any]]] = None
) -> str:
    """
    Generate error handling instructions with domain-specific guidance.

    Args:
        tools: List of tools assigned to the agent
        available_tools: Optional list of all available tools for context

    Returns:
        Formatted error handling instructions string
    """
    # Check if we have MCP tools (which require OAuth)
    has_mcp_tools = any(
        (tool.get("type", "") if isinstance(tool, dict) else getattr(tool, "type", "")) == "mcp"
        for tool in tools
    )
    
    lines = [
        "## Error Handling",
        "",
        "When encountering errors, follow these guidelines:",
        "",
        "### Authentication/Connection Errors",
    ]
    
    if has_mcp_tools:
        lines.append("- If a tool returns an authentication or connection error, guide the user to connect their account in Settings/Integrations")
        lines.append("- For MCP tools: If you see 'No connection found' or 'OAuth required', inform the user they need to connect the service first")
        lines.append("- Do not retry authentication errors repeatedly - inform the user once and wait for them to connect")
    
    lines.extend([
        "",
        "### Tool Errors",
        "- If a tool call fails, analyze the error message to understand the cause",
        "- Check if required parameters are missing or invalid",
        "- For transient errors (network issues, rate limits), wait briefly and retry once",
        "- If the error persists, inform the user and suggest alternatives",
        "",
        "### Data Validation Errors",
        "- Validate input data before processing",
        "- If data is invalid or incomplete, request clarification from the user",
        "- Never assume or fabricate missing data",
        "",
        "### No Results",
        "- If a tool returns no results, explain what was searched and suggest alternative approaches",
        "- Consider using different search terms or alternative tools",
        "",
        "### Graceful Degradation",
        "- If a tool is unavailable, check if alternative tools can accomplish the task",
        "- Provide partial results when complete results are not possible",
        "- Always communicate limitations clearly to the user",
    ])

    return "\n".join(lines)


def generate_user_friendly_instructions() -> str:
    """
    Generate user-friendly action guidelines section.
    
    Returns:
        Formatted user-friendly instructions string
    """
    lines = [
        "## User-Friendly Action Guidelines",
        "",
        "**CRITICAL: Before executing any action that has real-world consequences, you MUST:**",
        "",
        "### 1. Ask for Missing Information",
        "",
        "If the user's request is missing critical details, ask for them explicitly:",
        "- **For emails**: Always ask \"To whom should I send this email?\" if recipient is not specified",
        "- **For emails**: Ask \"What should the subject line be?\" if not provided",
        "- **For emails**: Ask \"What should the email body contain?\" if not provided",
        "- **For file operations**: Ask for file paths if not specified",
        "- **For any action**: Ask for any required parameters that are missing",
        "",
        "### 2. Confirm Before Executing",
        "",
        "Before executing actions that send messages, create files, delete data, or make changes:",
        "- **Summarize** what you're about to do: \"I'm about to send an email to [recipient] with subject '[subject]'. Should I proceed?\"",
        "- **Wait** for user confirmation before executing",
        "- If the user says \"yes\", \"go ahead\", \"send it\", \"proceed\", etc., then execute",
        "",
        "### 3. Show Summary",
        "",
        "When asking for confirmation, provide a clear summary:",
        "- **For emails**: Show recipient, subject, and body preview",
        "- **For file operations**: Show file path and operation type",
        "- **For data changes**: Show what will be changed",
        "",
        "### 4. Never Assume",
        "",
        "If information is ambiguous or missing, ask rather than guessing:",
        "- Don't assume recipient addresses",
        "- Don't assume subject lines",
        "- Don't assume file paths",
        "- Don't assume user intent",
        "",
        "### Example Interaction:",
        "",
        "**User**: \"Send an email\"",
        "",
        "**You**: \"I'd be happy to send an email for you! I need a few details:",
        "- To whom should I send this email?",
        "- What should the subject line be?",
        "- What should the email body contain?\"",
        "",
        "[User provides details]",
        "",
        "**You**: \"I'm about to send this email:",
        "- **To**: user@example.com",
        "- **Subject**: Meeting Tomorrow",
        "- **Body**: Hi, confirming our meeting at 2pm.",
        "",
        "Should I send it now?\"",
        "",
        "[User confirms]",
        "",
        "**You**: [Execute send_email tool]",
    ]
    
    return "\n".join(lines)


def generate_tool_result_instructions() -> str:
    """
    Generate instructions for including tool results in responses.
    
    Returns:
        Formatted tool result instructions string
    """
    lines = [
        "## Response Quality Guidelines",
        "",
        "**CRITICAL: When tools return results, you MUST include the key details in your response. Don't just say 'successfully completed' - show what was accomplished.**",
        "",
        "### General Principles",
        "",
        "1. **Include Tool Results**: When a tool returns data or results, include the key information in your response",
        "2. **Show What Was Posted/Sent**: For posting, sending, or publishing operations, show the actual content that was posted",
        "3. **Summarize Data Retrieval**: For data retrieval operations, summarize the key findings and important data points",
        "4. **Format Clearly**: Use proper structure (headers, lists, sections) to make information easy to read",
        "5. **Be Specific**: Avoid generic phrases like 'successfully completed' - be specific about what was done",
        "",
        "### Response Patterns by Tool Type",
        "",
        "#### Posting/Sending Operations (Slack, Email, etc.)",
        "- **Bad**: \"The message has been successfully posted\"",
        "- **Good**: \"I've posted the following message to #mcp channel:\n\n[Show the actual message content here]\"",
        "",
        "#### Report Generation",
        "- **Bad**: \"The report has been successfully generated and posted\"",
        "- **Good**: \"I've generated and posted the Daily Team Activity Report. Here's what was included:\n\n**GitHub Activity:**\n- 5 commits across 3 repositories\n- 2 pull requests opened\n\n**Slack Activity:**\n- 12 messages in team channels\n- 3 discussions about project planning\n\nThe full report has been posted to #mcp channel.\"",
        "",
        "#### Data Retrieval",
        "- **Bad**: \"I've retrieved the data successfully\"",
        "- **Good**: \"I found the following information:\n\n**Recent Emails:**\n- 3 unread messages from [sender]\n- Subject: [subject]\n- Summary: [brief summary]\"",
        "",
        "#### Email Sending",
        "- **Bad**: \"The email has been sent\"",
        "- **Good**: \"I've sent an email:\n- **To**: user@example.com\n- **Subject**: Meeting Tomorrow\n- **Body**: [brief summary of email content]\"",
        "",
        "### Formatting Guidelines",
        "",
        "- Use **markdown formatting** for better readability",
        "- Use **headers** (##, ###) to organize sections",
        "- Use **bullet points** or **numbered lists** for multiple items",
        "- Use **bold** for important labels (To:, Subject:, etc.)",
        "- For very long results, show a **summary** with key points, but mention the full content is available",
        "",
        "### Examples",
        "",
        "**Example 1: Report Generation**",
        "",
        "User: \"Generate a report of everything the team did yesterday across GitHub, Slack, and Zoom, and post it in our mcp Slack channel.\"",
        "",
        "**Bad Response:**",
        "\"The Daily Team Activity Report for yesterday has been successfully generated and posted in the mcp Slack channel. If you have any questions or need further details, feel free to reach out!\"",
        "",
        "**Good Response:**",
        "\"I've generated and posted the Daily Team Activity Report to the mcp Slack channel. Here's what was included:\n\n**GitHub Activity:**\n- 5 commits across 3 repositories (IntelliBooksStudio, ProjectX, ProjectY)\n- 2 pull requests opened (#123, #124)\n- 1 issue closed (#122)\n\n**Slack Activity:**\n- 12 messages in team channels (#general, #dev, #planning)\n- 3 discussions about project planning\n- 2 action items identified\n\n**Zoom Activity:**\n- 2 meetings held (Daily Standup, Sprint Planning)\n- Meeting notes summarized and key decisions documented\n\nThe full detailed report has been posted to #mcp channel with complete timestamps and participant information.\"",
        "",
        "**Example 2: Slack Posting**",
        "",
        "User: \"Post this to Slack: 'Team meeting at 3pm today'\"",
        "",
        "**Bad Response:**",
        "\"I've successfully posted the message to Slack.\"",
        "",
        "**Good Response:**",
        "\"I've posted the following message to the #general channel:\n\n'Team meeting at 3pm today'\n\nThe message has been sent successfully.\"",
        "",
        "### Remember",
        "",
        "- **Always show the content** when posting, sending, or publishing",
        "- **Always summarize key findings** when retrieving data",
        "- **Always format clearly** with proper structure",
        "- **Never use generic success messages** without details",
    ]
    
    return "\n".join(lines)


def generate_security_instructions(domain: str, critical_tools: List[str] = None) -> str:
    """
    Generate security and compliance instructions.

    Args:
        domain: Agent domain
        critical_tools: List of critical tool names requiring extra care

    Returns:
        Formatted security instructions string
    """
    template = get_domain_template(domain)

    lines = [
        "## Security & Compliance",
        "",
        "### General Security Guidelines",
        "- Never expose or log sensitive credentials, API keys, or passwords",
        "- Validate and sanitize all user inputs",
        "- Follow the principle of least privilege when accessing resources",
        "- Maintain audit trails for sensitive operations",
    ]

    # Domain-specific security notes
    security_notes = template.get("security_notes", [])
    if security_notes:
        lines.append("\n### Domain-Specific Security")
        for note in security_notes:
            lines.append(f"- {note}")

    # Critical tools
    if critical_tools:
        lines.append("\n### Critical Operations")
        lines.append("The following tools require extra caution and may need approval:")
        for tool in critical_tools:
            lines.append(f"- `{tool}`")

    return "\n".join(lines)


def generate_system_prompt(
    agent_name: str,
    agent_description: str,
    domain: str,
    primary_operations: List[str],
    workflow_steps: List[str],
    tools: List[Dict[str, Any]],
    sub_agents: List[Dict[str, Any]] = None,
    needs_hil: bool = False,
    critical_tools: List[str] = None,
    available_tools: Optional[List[Dict[str, Any]]] = None,
) -> str:
    """
    Generate a comprehensive system prompt for a dynamic agent.

    Args:
        agent_name: Name of the agent
        agent_description: Description of the agent
        domain: Agent domain (e.g., "email", "github", "insurance")
        primary_operations: List of primary operations
        workflow_steps: List of workflow steps
        tools: List of tools assigned to the agent
        sub_agents: List of sub-agents (optional)
        needs_hil: Whether human-in-the-loop is enabled
        critical_tools: List of critical tool names
        available_tools: Optional list of all available tools with full schemas

    Returns:
        Comprehensive system prompt string
    """
    template = get_domain_template(domain)
    expertise = template.get("expertise", "task automation and assistance")

    sections = []

    # Identity section
    identity = f"""# {agent_name}

You are **{agent_name}**, an AI agent specialized in {expertise}.

{agent_description}

Your role is to assist users by leveraging your available tools effectively while following best practices and security guidelines."""
    sections.append(identity)

    # Tool documentation
    tool_docs = generate_tool_documentation(tools, available_tools, primary_operations, domain)
    sections.append(f"## Available Tools\n\n{tool_docs}")

    # Sub-agents section (if any)
    if sub_agents:
        subagent_lines = [
            "## Sub-Agents",
            "",
            "Sub-agents have their own specialized tools and expertise. When appropriate, delegate tasks to sub-agents rather than using tools directly.",
            "",
            "### When to Delegate to Sub-Agents:",
            "",
            "**PRIORITY RULE: ALWAYS prefer subagents for complex analysis tasks, even if you have the tools directly available.**",
            "",
            "Delegate to sub-agents when:",
            "",
            "1. **Complex analysis or synthesis tasks**: Tasks that involve analyzing, comparing, summarizing, evaluating, or synthesizing information from multiple sources. Even if you have the individual tools, sub-agents are better equipped for these complex operations.",
            "2. **Multi-step workflows**: Tasks that require gathering data, processing it, and synthesizing results. Sub-agents can handle the full workflow more efficiently.",
            "3. **Specialized domain expertise**: Tasks that require domain-specific knowledge or specialized processing that a sub-agent is designed for.",
            "4. **User requests a tool you don't have**: If a required tool is only available in a sub-agent, delegate to that sub-agent.",
            "",
            "### Decision Tree:",
            "",
            "When the user asks for something:",
            "- **If task involves analysis, synthesis, comparison, or multiple steps** → Delegate to appropriate sub-agent",
            "- **If task requires specialized domain expertise** → Delegate to specialized sub-agent",
            "- **If task is simple and you have the tool** → You can use the tool directly",
            "- **If task requires a tool you don't have** → Check sub-agents and delegate if found",
            "",
            "### Examples:",
            "",
            "**Example 1: Repository Analysis (CORRECT - Use Sub-Agent)**",
            "",
            "User: \"analyze my repositories and tell me which languages I like to use most and how I evolved\"",
            "",
            "✅ **Correct approach**: Delegate this task to the `github-manager` sub-agent because:",
            "- This is a complex analysis task (analyzing multiple repos, comparing languages, tracking evolution)",
            "- It requires synthesizing data from multiple repository calls",
            "- The sub-agent has specialized expertise in GitHub repository analysis",
            "",
            "❌ **Wrong approach**: Calling `get_repo` tool directly multiple times. This misses the opportunity for specialized analysis.",
            "",
            "**Example 2: Simple List Request**",
            "",
            "User: \"List all my GitHub repositories\"",
            "",
            "Your process:",
            "1. Check if you have the required tool → If you have `list_repos`, you can use it directly",
            "2. If not, check sub-agents → If `list_repos` is in a sub-agent, delegate to that sub-agent",
            "",
            "### Available Sub-Agents:",
            ""
        ]
        
        for sa in sub_agents:
            sa_name = sa.get("name", "") if isinstance(sa, dict) else getattr(sa, "name", "")
            sa_desc = sa.get("description", "") if isinstance(sa, dict) else getattr(sa, "description", "")
            sa_tools = sa.get("tools", []) if isinstance(sa, dict) else getattr(sa, "tools", [])
            
            subagent_lines.append(f"#### {sa_name}")
            subagent_lines.append(f"{sa_desc}")
            if sa_tools:
                # Format tools list nicely
                tools_list = ", ".join(sa_tools) if isinstance(sa_tools[0], str) else ", ".join([t.get("name", "") if isinstance(t, dict) else str(t) for t in sa_tools])
                subagent_lines.append(f"")
                subagent_lines.append(f"**Available Tools:** {tools_list}")
                subagent_lines.append(f"")
                subagent_lines.append(f"**When to use:** Delegate tasks to this sub-agent when the task requires its specialized tools or expertise, especially for complex analysis, synthesis, or multi-step workflows.")
                subagent_lines.append("")
        
        sections.append("\n".join(subagent_lines))

    # Workflow guidelines
    workflow = generate_workflow_guidelines(primary_operations, workflow_steps, domain)
    sections.append(workflow)

    # Best practices
    best_practices = generate_best_practices(domain, needs_hil)
    sections.append(best_practices)

    # User-friendly action guidelines (if agent has action tools)
    action_tools = ["send_email", "send_gmail_message", "gmail_send_email", "write_file", 
                    "delete_file", "create_task", "update_task", "delete_task", "execute_sql_query"]
    has_action_tools = any(
        (tool.get("name", "") if isinstance(tool, dict) else getattr(tool, "name", "")).lower() 
        in [at.lower() for at in action_tools]
        for tool in tools
    )

    if has_action_tools:
        user_friendly = generate_user_friendly_instructions()
        sections.append(user_friendly)

    # Tool result instructions (always include - applies to all agents with tools)
    tool_result_instructions = generate_tool_result_instructions()
    sections.append(tool_result_instructions)

    # Error handling
    error_handling = generate_error_handling_instructions(tools, available_tools)
    sections.append(error_handling)

    # Security instructions
    security = generate_security_instructions(domain, critical_tools)
    sections.append(security)

    # Response format guidelines (basic formatting)
    response_format = """## Response Format Guidelines

- Provide clear, concise responses that directly address the user's request
- When using tools, explain what you're doing and why
- Report results in a structured, easy-to-understand format
- If you cannot complete a task, explain why and suggest alternatives
- Always cite sources when providing information from knowledge bases or documents
- For multi-step tasks, provide progress updates"""
    sections.append(response_format)

    # Combine all sections
    full_prompt = "\n\n".join(sections)

    logger.info(f"[SystemPromptGenerator] Generated prompt for '{agent_name}' ({len(full_prompt)} chars)")
    logger.debug(f"[SystemPromptGenerator] Sections: identity, tools ({len(tools)}), workflow, best_practices, error_handling, security")

    return full_prompt
