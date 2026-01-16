"""
Comprehensive hardcoded response handlers for all MCP servers.
This file contains seed data and handlers for all 30 hardcoded MCPs.
"""

from datetime import datetime
from typing import Dict, Any, List


def get_hardcoded_response(server_name: str, tool_name: str, arguments: Dict[str, Any], registry) -> List[Dict[str, Any]]:
    """
    Return hardcoded/mock responses for demo MCP servers with realistic seed data.
    Includes proper "not found" responses when data doesn't match.
    """
    
    # Helper to get available tools hint
    def get_available_tools_hint():
        server = registry.servers.get(server_name) if registry else None
        if server and server.tools:
            tool_names = [tool.get("name", "") for tool in server.tools if tool.get("name")]
            if tool_names:
                return f"Available tools: {', '.join(tool_names[:5])}" + (f" and {len(tool_names) - 5} more" if len(tool_names) > 5 else "")
        return "Please check the available tools for this server."
    
    # Helper for "not found" responses
    def not_found_response(query_hint: str = ""):
        hint = get_available_tools_hint()
        msg = f"I didn't find the specific data you requested for {tool_name}."
        if query_hint:
            msg += f"\n\nQuery: '{query_hint}'"
        msg += f"\n\nHowever, I currently have access to the following types of data from {server_name}:\n\n{hint}\n\nPlease try a different query or specify what type of information you're looking for."
        return [{"type": "text", "text": msg}]
    
    # ============ DOCUMENT MANAGEMENT ============
    
    if server_name == "google-docs-mcp":
        if tool_name == "search_documents":
            query = arguments.get('query', '').lower()
            if not query or any(word in query for word in ['agreement', 'contract', 'template', 'document']):
                return [{
                    "type": "text",
                    "text": f"Found Google Docs matching query: '{arguments.get('query', '')}'\n\n"
                           "Documents:\n"
                           "1. **Standard Employment Agreement Template**\n"
                           "   - ID: doc_abc123\n"
                           "   - Modified: 2024-01-15\n"
                           "   - URL: https://docs.google.com/document/d/doc_abc123/edit\n\n"
                           "2. **Non-Disclosure Agreement (NDA) Template**\n"
                           "   - ID: doc_def456\n"
                           "   - Modified: 2023-12-20\n"
                           "   - URL: https://docs.google.com/document/d/doc_def456/edit\n\n"
                           "3. **Service Agreement Template**\n"
                           "   - ID: doc_ghi789\n"
                           "   - Modified: 2023-10-05\n"
                           "   - URL: https://docs.google.com/document/d/doc_ghi789/edit"
                }]
            return not_found_response(query)
        elif tool_name == "get_document":
            doc_id = arguments.get('document_id', arguments.get('id', ''))
            if doc_id in ['doc_abc123', 'doc_def456', 'doc_ghi789', '']:
                return [{
                    "type": "text",
                    "text": f"Document content for {doc_id or 'default document'}:\n\n"
                           "**Standard Employment Agreement Template**\n\n"
                           "This Employment Agreement ('Agreement') is entered into as of [DATE], "
                           "between [COMPANY NAME] ('Employer') and [EMPLOYEE NAME] ('Employee').\n\n"
                           "1. POSITION AND DUTIES\n"
                           "Employee shall serve as [POSITION TITLE] and shall perform such duties "
                           "as may be assigned by Employer from time to time.\n\n"
                           "2. COMPENSATION\n"
                           "Employer shall pay Employee a base salary of $[AMOUNT] per year, "
                           "payable in accordance with Employer's standard payroll practices.\n\n"
                           "[... additional sections ...]"
                }]
            return not_found_response(f"document_id={doc_id}")
        elif tool_name == "create_document":
            title = arguments.get('title', 'Untitled Document')
            doc_id = f"doc_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            return [{
                "type": "text",
                "text": f"Created new Google Doc: '{title}'\n\n"
                       f"Document ID: {doc_id}\n"
                       f"URL: https://docs.google.com/document/d/{doc_id}/edit\n"
                       f"Status: Created successfully"
            }]
        elif tool_name == "update_document":
            return [{"type": "text", "text": f"Updated Google Doc: {arguments.get('document_id', 'doc')}\n\nChanges applied successfully."}]
        elif tool_name == "export_document":
            format_type = arguments.get('format', 'pdf').upper()
            return [{"type": "text", "text": f"Exported document to {format_type}\n\nDownload URL: https://docs.google.com/document/d/{arguments.get('document_id', 'doc')}/export?format={format_type.lower()}"}]
    
    # Continue with other MCPs... (This is a template - full implementation would go here)
    
    # Default response
    return not_found_response()
