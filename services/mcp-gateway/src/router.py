"""
MCP Router - Routes MCP calls to appropriate servers.
"""

import logging
from typing import Any

import httpx

from .registry import MCPRegistry

logger = logging.getLogger(__name__)


class MCPRouter:
    """Routes MCP calls to registered servers."""

    def __init__(self, registry: MCPRegistry):
        self.registry = registry
        self._http_client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._http_client is None:
            self._http_client = httpx.AsyncClient(timeout=30.0)
        return self._http_client

    async def close(self):
        """Close the HTTP client."""
        if self._http_client:
            await self._http_client.aclose()
            self._http_client = None

    async def call_tool(
        self,
        server_name: str,
        tool_name: str,
        arguments: dict[str, Any],
        session_id: str | None = None,
        trace_id: str | None = None,
        connection_id: str | None = None,
    ) -> Any:
        """Call a tool on a specific MCP server."""
        logger.info(f"🔄 [MCP Router] Calling {server_name}/{tool_name}")
        logger.info(f"   📋 Arguments: {arguments}")
        logger.info(f"   🔐 Connection ID: {connection_id}")
        
        server = self.registry.servers.get(server_name)
        if not server:
            raise ValueError(f"Server not found: {server_name}")

        # Check server health before calling
        if server.status != "available":
            # Try to check health before failing
            health_status = await self.check_server_health(server_name)
            if health_status.get("status") != "available":
                raise ValueError(
                    f"Server {server_name} is not available (status: {server.status}). "
                    f"Please ensure the MCP server is running at {server.endpoint}. "
                    f"Error: {health_status.get('error', 'Unknown error')}"
                )

        client = await self._get_client()

        # Build MCP request
        mcp_request = {
            "jsonrpc": "2.0",
            "id": trace_id or "1",
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": arguments,
            },
        }
        
        logger.info(f"   📤 MCP Request params.arguments: {arguments}")

        # Add session context if provided
        if session_id:
            if "params" not in mcp_request:
                mcp_request["params"] = {}
            if "_meta" not in mcp_request["params"]:
                mcp_request["params"]["_meta"] = {}
            mcp_request["params"]["_meta"]["session_id"] = session_id

        # Add connection_id for agent isolation if provided
        if connection_id:
            if "_meta" not in mcp_request["params"]:
                mcp_request["params"]["_meta"] = {}
            mcp_request["params"]["_meta"]["connection_id"] = connection_id

        try:
            # Handle hardcoded/demo servers
            if server.transport == "hardcoded":
                logger.info(f"   🎭 [DEMO MODE] Returning hardcoded response for {server_name}/{tool_name}")
                return await self._get_hardcoded_response(server_name, tool_name, arguments)

            if server.transport == "http":
                response = await client.post(
                    f"{server.endpoint}/mcp",
                    json=mcp_request,
                    headers={"Content-Type": "application/json"},
                )
                response.raise_for_status()
                result = response.json()

                # Check if error is truthy (not just present) - MCP returns "error": null on success
                if result.get("error"):
                    raise ValueError(result["error"].get("message", "Unknown error"))

                return result.get("result", {}).get("content", [])

            else:
                raise ValueError(f"Unsupported transport: {server.transport}")

        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error calling {server_name}/{tool_name}: {e}")
            await self.registry.update_server_status(server_name, "degraded")
            raise
        except httpx.ConnectError as e:
            logger.error(f"Connection error to {server_name}: {e}")
            await self.registry.update_server_status(server_name, "unavailable")
            raise
        except Exception as e:
            logger.error(f"Error calling {server_name}/{tool_name}: {e}")
            raise

    async def read_resource(
        self,
        server_name: str,
        uri: str,
        session_id: str | None = None,
    ) -> Any:
        """Read a resource from an MCP server."""
        server = self.registry.servers.get(server_name)
        if not server:
            raise ValueError(f"Server not found: {server_name}")

        # Handle hardcoded servers - return mock resource data
        if server.transport == "hardcoded":
            logger.info(f"   🎭 [DEMO MODE] Returning hardcoded resource for {server_name}: {uri}")
            return [{
                "uri": uri,
                "mimeType": "text/plain",
                "text": f"[DEMO MODE] Mock resource content for {uri} from {server_name}"
            }]

        client = await self._get_client()

        mcp_request = {
            "jsonrpc": "2.0",
            "id": "1",
            "method": "resources/read",
            "params": {
                "uri": uri,
            },
        }

        try:
            if server.transport == "http":
                response = await client.post(
                    f"{server.endpoint}/mcp",
                    json=mcp_request,
                )
                response.raise_for_status()
                result = response.json()

                # Check if error is truthy (not just present) - MCP returns "error": null on success
                if result.get("error"):
                    raise ValueError(result["error"].get("message", "Unknown error"))

                return result.get("result", {}).get("contents", [])

            else:
                raise ValueError(f"Unsupported transport: {server.transport}")

        except Exception as e:
            logger.error(f"Error reading resource {uri} from {server_name}: {e}")
            raise

    async def list_tools(self, server_name: str) -> list[dict[str, Any]]:
        """List all tools from a specific server."""
        server = self.registry.servers.get(server_name)
        if not server:
            raise ValueError(f"Server not found: {server_name}")

        # Handle hardcoded servers - return tools from registry
        if server.transport == "hardcoded":
            logger.info(f"   🎭 [DEMO MODE] Returning hardcoded tools list for {server_name}")
            # Convert tool dicts from registry to MCP format
            tools = []
            for tool in server.tools:
                tools.append({
                    "name": tool.get("name"),
                    "description": tool.get("description"),
                    "inputSchema": {
                        "type": "object",
                        "properties": {},
                        "required": []
                    }
                })
            return tools

        client = await self._get_client()

        mcp_request = {
            "jsonrpc": "2.0",
            "id": "1",
            "method": "tools/list",
            "params": {},
        }

        try:
            if server.transport == "http":
                response = await client.post(
                    f"{server.endpoint}/mcp",
                    json=mcp_request,
                )
                response.raise_for_status()
                result = response.json()

                return result.get("result", {}).get("tools", [])

            else:
                raise ValueError(f"Unsupported transport: {server.transport}")

        except Exception as e:
            logger.error(f"Error listing tools from {server_name}: {e}")
            raise

    async def check_server_health(self, server_name: str) -> dict[str, Any]:
        """Check health of a specific server."""
        server = self.registry.servers.get(server_name)
        if not server:
            return {"name": server_name, "status": "not_found"}

        client = await self._get_client()

        try:
            # Hardcoded servers are always "available" (demo mode)
            if server.transport == "hardcoded":
                await self.registry.update_server_status(server_name, "available")
                return {
                    "name": server_name,
                    "status": "available",
                    "mode": "demo",
                    "note": "Hardcoded responses for demonstration"
                }

            if server.transport == "http":
                response = await client.get(
                    f"{server.endpoint}/health",
                    timeout=5.0,
                )

                if response.status_code == 200:
                    await self.registry.update_server_status(server_name, "available")
                    return {
                        "name": server_name,
                        "status": "available",
                        "response_time_ms": response.elapsed.total_seconds() * 1000,
                    }
                else:
                    await self.registry.update_server_status(server_name, "degraded")
                    return {
                        "name": server_name,
                        "status": "degraded",
                        "status_code": response.status_code,
                    }

            else:
                return {"name": server_name, "status": "unknown", "transport": server.transport}

        except httpx.ConnectError:
            await self.registry.update_server_status(server_name, "unavailable")
            return {"name": server_name, "status": "unavailable", "error": "Connection refused"}
        except httpx.TimeoutException:
            await self.registry.update_server_status(server_name, "degraded")
            return {"name": server_name, "status": "degraded", "error": "Timeout"}
        except Exception as e:
            await self.registry.update_server_status(server_name, "unavailable")
            return {"name": server_name, "status": "unavailable", "error": str(e)}

    async def check_all_health(self) -> list[dict[str, Any]]:
        """Check health of all registered servers."""
        import asyncio

        tasks = [
            self.check_server_health(name)
            for name in self.registry.servers.keys()
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        return [
            r if isinstance(r, dict) else {"error": str(r)}
            for r in results
        ]

    async def _get_hardcoded_response(
        self,
        server_name: str,
        tool_name: str,
        arguments: dict[str, Any]
    ) -> list[dict[str, Any]]:
        """
        Return hardcoded/mock responses for demo MCP servers.

        This allows showcasing agent capabilities without building real integrations.
        """
        from datetime import datetime

        # Google Docs responses
        if server_name == "google-docs-mcp":
            if tool_name == "search_documents":
                return [{
                    "type": "text",
                    "text": f"[DEMO] Found Google Docs matching query: '{arguments.get('query', '')}'\n\n"
                           "Documents:\n"
                           "1. **Standard Employment Agreement Template**\n"
                           "   - ID: doc_abc123\n"
                           "   - Modified: 2024-01-15\n"
                           "   - Snippet: 'This agreement is entered into on [DATE] between [EMPLOYER] and [EMPLOYEE]...'\n\n"
                           "2. **Non-Disclosure Agreement (NDA) Template**\n"
                           "   - ID: doc_def456\n"
                           "   - Modified: 2023-12-20\n"
                           "   - Snippet: 'This Non-Disclosure Agreement (the Agreement) is effective as of [DATE]...'"
                }]
            elif tool_name == "create_document":
                return [{
                    "type": "text",
                    "text": f"[DEMO] Created new Google Doc: '{arguments.get('title', 'Untitled')}'\n"
                           f"Document ID: doc_{datetime.now().strftime('%Y%m%d_%H%M%S')}\n"
                           f"URL: https://docs.google.com/document/d/demo_doc_id/edit"
                }]

        # SharePoint responses
        elif server_name == "sharepoint-mcp":
            if tool_name == "search_documents":
                return [{
                    "type": "text",
                    "text": f"[DEMO] SharePoint search results for: '{arguments.get('query', '')}'\n\n"
                           "Found documents:\n"
                           "1. **Corporate Policy - Employee Handbook 2024.pdf**\n"
                           "   - Site: Legal Department\n"
                           "   - Path: /sites/legal/Shared Documents/Policies\n"
                           "   - Modified: 2024-01-10\n\n"
                           "2. **Contract Template - Services Agreement.docx**\n"
                           "   - Site: Legal Department\n"
                           "   - Path: /sites/legal/Shared Documents/Templates\n"
                           "   - Modified: 2023-11-15"
                }]

        # Epic EHR responses
        elif server_name == "epic-ehr-mcp":
            if tool_name == "get_patient":
                patient_id = arguments.get('patient_id', 'MRN_12345')
                return [{
                    "type": "text",
                    "text": f"[DEMO] Patient information for {patient_id}:\n\n"
                           "**Demographics:**\n"
                           "- Name: Marcus Lee\n"
                           "- DOB: 1985-03-15\n"
                           "- MRN: MRN_12345\n"
                           "- Phone: 555-123-4567\n"
                           "- Primary Physician: Dr. Sarah Johnson\n\n"
                           "**Active Medications:**\n"
                           "- Lisinopril 10mg (once daily)\n"
                           "- Metformin 500mg (twice daily)\n\n"
                           "**Allergies:**\n"
                           "- Penicillin (severe reaction)\n"
                           "- Latex (contact dermatitis)"
                }]
            elif tool_name == "search_patients":
                query = arguments.get('query', '')
                return [{
                    "type": "text",
                    "text": f"[DEMO] Patient search results for: '{query}'\n\n"
                           "Found 2 patients:\n"
                           "1. Marcus Lee (MRN: MRN_12345) - DOB: 1985-03-15\n"
                           "2. Maria Lee (MRN: MRN_67890) - DOB: 1990-07-22"
                }]

        # Salesforce CRM responses
        elif server_name == "salesforce-mcp":
            if tool_name == "query_leads":
                return [{
                    "type": "text",
                    "text": "[DEMO] Salesforce leads query results:\n\n"
                           "**Recent Leads:**\n"
                           "1. Acme Corp - Status: Qualified, Owner: John Smith\n"
                           "2. TechStart Inc - Status: New, Owner: Jane Doe\n"
                           "3. GlobalSoft Ltd - Status: Working, Owner: Bob Johnson\n\n"
                           "Total leads: 3"
                }]
            elif tool_name == "search_records":
                query = arguments.get('query', '')
                return [{
                    "type": "text",
                    "text": f"[DEMO] Salesforce search for: '{query}'\n\n"
                           "Found records across objects:\n"
                           "- 5 Accounts\n"
                           "- 12 Contacts\n"
                           "- 8 Opportunities\n"
                           "- 15 Leads"
                }]

        # PDF Tools responses
        elif server_name == "pdf-tools-mcp":
            if tool_name == "extract_text":
                return [{
                    "type": "text",
                    "text": f"[DEMO] Extracted text from PDF: {arguments.get('file_path', 'document.pdf')}\n\n"
                           "--- Extracted Content ---\n"
                           "EMPLOYMENT AGREEMENT\n\n"
                           "This Employment Agreement ('Agreement') is entered into as of January 1, 2024, "
                           "between ABC Company ('Employer') and John Doe ('Employee').\n\n"
                           "1. POSITION AND DUTIES\n"
                           "Employee shall serve as Senior Software Engineer...\n\n"
                           "2. COMPENSATION\n"
                           "Employer shall pay Employee a base salary of $120,000 per year...\n\n"
                           "[... rest of document ...]"
                }]

        # Zendesk responses
        elif server_name == "zendesk-mcp":
            if tool_name == "list_tickets":
                return [{
                    "type": "text",
                    "text": "[DEMO] Recent support tickets:\n\n"
                           "1. **Ticket #1001** - Login issues with mobile app\n"
                           "   Status: Open | Priority: High | Assignee: Support Team\n\n"
                           "2. **Ticket #1002** - Payment processing error\n"
                           "   Status: Pending | Priority: Urgent | Assignee: Jane Smith\n\n"
                           "3. **Ticket #1003** - Feature request: Export to CSV\n"
                           "   Status: Open | Priority: Low | Assignee: Product Team"
                }]

        # DocuSign responses
        elif server_name == "docusign-mcp":
            if tool_name == "send_envelope":
                return [{
                    "type": "text",
                    "text": f"[DEMO] Document sent for signature via DocuSign\n\n"
                           f"Envelope ID: ENV_{datetime.now().strftime('%Y%m%d_%H%M%S')}\n"
                           f"Recipients: {', '.join(arguments.get('recipients', ['recipient@example.com']))}\n"
                           f"Status: Sent\n"
                           f"Tracking URL: https://demo.docusign.net/signing/envelope_id"
                }]

        # HubSpot CRM responses
        elif server_name == "hubspot-mcp":
            if tool_name == "get_contacts":
                return [{
                    "type": "text",
                    "text": "[DEMO] HubSpot contacts:\n\n"
                           "1. **Sarah Johnson** - sarah.johnson@company.com\n"
                           "   Company: Tech Solutions Inc | Lifecycle Stage: Customer\n\n"
                           "2. **Michael Chen** - michael.chen@startup.io\n"
                           "   Company: StartUp Labs | Lifecycle Stage: Lead"
                }]

        # Default response for any hardcoded tool
        return [{
            "type": "text",
            "text": f"[DEMO MODE] Hardcoded response for {server_name}/{tool_name}\n\n"
                   f"This is a demonstration of the {tool_name} tool.\n"
                   f"Arguments received: {arguments}\n\n"
                   f"In production, this would return real data from {server_name}."
        }]
