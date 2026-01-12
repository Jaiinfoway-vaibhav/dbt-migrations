"""
Human-in-the-Loop (HIL) Approval Rules Engine.

This module provides smart approval logic that analyzes tool arguments
to determine if an action truly requires user approval, rather than
blanket approval for all tool calls.
"""

import re
import logging
from typing import Dict, Any, Optional, Callable, List

logger = logging.getLogger(__name__)


class ApprovalRule:
    """Base class for approval rules."""
    
    def __init__(self, name: str, description: str, condition: Callable[[Dict[str, Any]], bool]):
        self.name = name
        self.description = description
        self.condition = condition
    
    def requires_approval(self, tool_name: str, tool_arguments: Dict[str, Any]) -> bool:
        """Check if this rule requires approval for the given tool call."""
        try:
            return self.condition(tool_name, tool_arguments)
        except Exception as e:
            logger.warning("Error evaluating approval rule %s: %s", self.name, e)
            return True  # Default to requiring approval on error


# Default smart rules for common tools
DEFAULT_APPROVAL_RULES: Dict[str, List[ApprovalRule]] = {
    "execute_sql_query": [
        ApprovalRule(
            name="sql_modify_data",
            description="Require approval for SQL queries that modify data (INSERT, UPDATE, DELETE, DROP, TRUNCATE, ALTER)",
            condition=lambda tool_name, args: _is_sql_modifying_query(args.get("query", ""))
        ),
        ApprovalRule(
            name="sql_destructive",
            description="Require approval for destructive SQL operations (DROP, TRUNCATE, DELETE without WHERE)",
            condition=lambda tool_name, args: _is_sql_destructive(args.get("query", ""))
        ),
    ],
    "send_email": [
        ApprovalRule(
            name="email_always",
            description="Always require approval for sending emails",
            condition=lambda tool_name, args: True  # Always require approval for email
        ),
    ],
    "send_gmail_message": [
        ApprovalRule(
            name="gmail_always",
            description="Always require approval for sending Gmail messages",
            condition=lambda tool_name, args: True  # Always require approval
        ),
    ],
    "delete_file": [
        ApprovalRule(
            name="delete_file_always",
            description="Always require approval for file deletion",
            condition=lambda tool_name, args: True  # Always require approval
        ),
    ],
    "write_file": [
        ApprovalRule(
            name="write_file_overwrite",
            description="Require approval when overwriting existing files or writing to sensitive paths",
            condition=lambda tool_name, args: _is_file_write_critical(args)
        ),
    ],
    "create_task": [
        ApprovalRule(
            name="create_task_always",
            description="Always require approval for task creation",
            condition=lambda tool_name, args: True  # Always require approval
        ),
    ],
    "update_task": [
        ApprovalRule(
            name="update_task_status",
            description="Require approval when changing task status or priority",
            condition=lambda tool_name, args: _is_task_update_critical(args)
        ),
    ],
    "delete_task": [
        ApprovalRule(
            name="delete_task_always",
            description="Always require approval for task deletion",
            condition=lambda tool_name, args: True  # Always require approval
        ),
    ],
}


def _is_sql_modifying_query(query: str) -> bool:
    """Check if SQL query modifies data."""
    if not query:
        return False
    
    query_upper = query.strip().upper()
    
    # SQL keywords that modify data
    modifying_keywords = [
        "INSERT", "UPDATE", "DELETE", "DROP", "TRUNCATE", 
        "ALTER", "CREATE", "GRANT", "REVOKE"
    ]
    
    # Check if query starts with a modifying keyword
    for keyword in modifying_keywords:
        if query_upper.startswith(keyword):
            return True
    
    return False


def _is_sql_destructive(query: str) -> bool:
    """Check if SQL query is destructive (DROP, TRUNCATE, or DELETE without WHERE)."""
    if not query:
        return False
    
    query_upper = query.strip().upper()
    
    # Destructive operations
    if query_upper.startswith("DROP") or query_upper.startswith("TRUNCATE"):
        return True
    
    # DELETE without WHERE clause is dangerous
    if query_upper.startswith("DELETE") and "WHERE" not in query_upper:
        return True
    
    return False


def _is_file_write_critical(args: Dict[str, Any]) -> bool:
    """Check if file write operation is critical."""
    file_path = args.get("file_path") or args.get("path") or args.get("filename") or ""
    
    if not file_path:
        return True  # Unknown path, require approval
    
    # Sensitive paths that always require approval
    sensitive_patterns = [
        r"\.(env|config|secret|key|pem|p12|pfx)",  # Config/secret files
        r"/etc/",  # System directories
        r"/root/",  # Root directory
        r"/\.(ssh|aws|gcp)/",  # Credential directories
    ]
    
    for pattern in sensitive_patterns:
        if re.search(pattern, file_path, re.IGNORECASE):
            return True
    
    # Check if overwriting (file exists check would be done by tool, but we can't check here)
    # For now, require approval for all writes to be safe
    return True


def _is_task_update_critical(args: Dict[str, Any]) -> bool:
    """Check if task update is critical (status change, priority change, etc.)."""
    # If updating status or priority, require approval
    if "status" in args or "priority" in args or "completed" in args:
        return True
    
    # If updating due_date or assignee, might be less critical but still require approval
    if "due_date" in args or "assignee" in args:
        return True
    
    # Simple description updates might not need approval
    return False


def requires_approval(
    tool_name: str,
    tool_arguments: Dict[str, Any],
    approval_rules: Optional[Dict[str, List[ApprovalRule]]] = None,
    default_behavior: str = "smart"  # "smart" (use rules) or "always" (always approve)
) -> tuple[bool, Optional[str]]:
    """
    Determine if a tool call requires approval based on smart rules.
    
    Args:
        tool_name: Name of the tool being called
        tool_arguments: Arguments passed to the tool
        approval_rules: Custom approval rules (defaults to DEFAULT_APPROVAL_RULES)
        default_behavior: What to do if no rules match ("smart" or "always")
    
    Returns:
        Tuple of (requires_approval: bool, reason: Optional[str])
    """
    if default_behavior == "always":
        return True, f"Tool {tool_name} requires approval (always mode)"
    
    # Use provided rules or default rules
    rules = approval_rules or DEFAULT_APPROVAL_RULES
    
    # Check if we have rules for this tool
    if tool_name not in rules:
        # No rules defined for this tool - default to not requiring approval
        # (user can still add it to critical_tools list for blanket approval)
        return False, None
    
    # Evaluate all rules for this tool
    tool_rules = rules[tool_name]
    for rule in tool_rules:
        if rule.requires_approval(tool_name, tool_arguments):
            return True, f"{rule.description}: {rule.name}"
    
    # No rules matched - doesn't require approval
    return False, None


def create_custom_rule(
    name: str,
    description: str,
    condition: Callable[[str, Dict[str, Any]], bool]
) -> ApprovalRule:
    """Create a custom approval rule."""
    return ApprovalRule(name, description, condition)

