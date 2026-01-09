"""
Custom Approval Rules Engine for Human-in-the-Loop.

Evaluates user-defined rules to determine if tool calls should be
auto-approved or require human approval based on tool arguments.
"""

import re
import logging
from typing import Dict, Any, Optional, List, Union

logger = logging.getLogger(__name__)


def extract_field_value(data: Dict[str, Any], field_path: str) -> Any:
    """
    Extract a value from nested dictionary using dot notation.
    
    Examples:
        extract_field_value({"amount": 5000}, "amount") -> 5000
        extract_field_value({"transaction": {"amount": 5000}}, "transaction.amount") -> 5000
        extract_field_value({"query": "SELECT * FROM users"}, "query") -> "SELECT * FROM users"
    
    Args:
        data: Dictionary to extract from
        field_path: Dot-separated path (e.g., "amount", "transaction.amount")
    
    Returns:
        Extracted value or None if path doesn't exist
    """
    try:
        parts = field_path.split(".")
        value = data
        for part in parts:
            if isinstance(value, dict):
                value = value.get(part)
            elif isinstance(value, list) and part.isdigit():
                value = value[int(part)]
            else:
                return None
            if value is None:
                return None
        return value
    except (KeyError, IndexError, ValueError, TypeError) as e:
        logger.debug("Failed to extract field %s: %s", field_path, e)
        return None


def evaluate_condition(
    field_value: Any,
    condition: str,
    rule_value: Union[str, int, float]
) -> bool:
    """
    Evaluate a condition between field value and rule value.
    
    Args:
        field_value: Value extracted from tool arguments
        condition: Condition operator ("<", ">", "==", "!=", "contains", "regex")
        rule_value: Value to compare against
    
    Returns:
        True if condition is met, False otherwise
    """
    if field_value is None:
        return False
    
    try:
        if condition == "<":
            # Numeric comparison
            field_num = float(field_value) if not isinstance(field_value, (int, float)) else field_value
            rule_num = float(rule_value) if not isinstance(rule_value, (int, float)) else rule_value
            return field_num < rule_num
        
        elif condition == ">":
            # Numeric comparison
            field_num = float(field_value) if not isinstance(field_value, (int, float)) else field_value
            rule_num = float(rule_value) if not isinstance(rule_value, (int, float)) else rule_value
            return field_num > rule_num
        
        elif condition == "==":
            # Exact match (supports both string and numeric)
            if isinstance(field_value, (int, float)) and isinstance(rule_value, (int, float)):
                return float(field_value) == float(rule_value)
            return str(field_value) == str(rule_value)
        
        elif condition == "!=":
            # Not equal
            if isinstance(field_value, (int, float)) and isinstance(rule_value, (int, float)):
                return float(field_value) != float(rule_value)
            return str(field_value) != str(rule_value)
        
        elif condition == "contains":
            # String contains
            field_str = str(field_value)
            rule_str = str(rule_value)
            return rule_str.lower() in field_str.lower()
        
        elif condition == "regex":
            # Regular expression match
            field_str = str(field_value)
            rule_str = str(rule_value)
            try:
                return bool(re.search(rule_str, field_str, re.IGNORECASE))
            except re.error as e:
                logger.warning("Invalid regex pattern %s: %s", rule_str, e)
                return False
        
        else:
            logger.warning("Unknown condition operator: %s", condition)
            return False
    
    except (ValueError, TypeError) as e:
        logger.debug("Error evaluating condition %s %s %s: %s", field_value, condition, rule_value, e)
        return False


def evaluate_custom_rules(
    tool_name: str,
    tool_arguments: Dict[str, Any],
    custom_rules: List[Dict[str, Any]]
) -> tuple[Optional[str], Optional[str]]:
    """
    Evaluate custom rules against a tool call.
    
    Args:
        tool_name: Name of the tool being called
        tool_arguments: Arguments passed to the tool
        custom_rules: List of custom rule dictionaries
    
    Returns:
        Tuple of (action, matched_rule_id):
        - action: "auto_approve" or "require_approval" if rule matched, None otherwise
        - matched_rule_id: ID of the rule that matched, None if no match
    """
    if not custom_rules:
        return None, None
    
    # Check auto-approve rules first (they take precedence)
    for rule in custom_rules:
        if rule.get("tool_name") != tool_name:
            continue
        
        if rule.get("action") == "auto_approve":
            field_path = rule.get("field", "")
            condition = rule.get("condition", "==")
            rule_value = rule.get("value")
            
            field_value = extract_field_value(tool_arguments, field_path)
            
            if evaluate_condition(field_value, condition, rule_value):
                logger.info(
                    "✅ Custom rule matched (auto-approve): tool=%s, field=%s, condition=%s, value=%s",
                    tool_name, field_path, condition, rule_value
                )
                return "auto_approve", rule.get("id")
    
    # Then check require_approval rules
    for rule in custom_rules:
        if rule.get("tool_name") != tool_name:
            continue
        
        if rule.get("action") == "require_approval":
            field_path = rule.get("field", "")
            condition = rule.get("condition", "==")
            rule_value = rule.get("value")
            
            field_value = extract_field_value(tool_arguments, field_path)
            
            if evaluate_condition(field_value, condition, rule_value):
                logger.info(
                    "🔔 Custom rule matched (require approval): tool=%s, field=%s, condition=%s, value=%s",
                    tool_name, field_path, condition, rule_value
                )
                return "require_approval", rule.get("id")
    
    return None, None

