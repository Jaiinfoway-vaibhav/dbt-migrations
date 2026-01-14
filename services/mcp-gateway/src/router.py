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
                query = arguments.get('query', '').lower()
                if not query or 'agreement' in query or 'contract' in query or 'template' in query:
                    return [{
                        "type": "text",
                        "text": f"Found Google Docs matching query: '{arguments.get('query', '')}'\n\n"
                               "Documents:\n"
                               "1. **Standard Employment Agreement Template**\n"
                               "   - ID: doc_abc123\n"
                               "   - Modified: 2024-01-15\n"
                               "   - URL: https://docs.google.com/document/d/doc_abc123/edit\n"
                               "   - Snippet: 'This agreement is entered into on [DATE] between [EMPLOYER] and [EMPLOYEE]...'\n\n"
                               "2. **Non-Disclosure Agreement (NDA) Template**\n"
                               "   - ID: doc_def456\n"
                               "   - Modified: 2023-12-20\n"
                               "   - URL: https://docs.google.com/document/d/doc_def456/edit\n"
                               "   - Snippet: 'This Non-Disclosure Agreement (the Agreement) is effective as of [DATE]...'\n\n"
                               "3. **Service Agreement Template**\n"
                               "   - ID: doc_ghi789\n"
                               "   - Modified: 2023-10-05\n"
                               "   - URL: https://docs.google.com/document/d/doc_ghi789/edit\n"
                               "   - Snippet: 'This Service Agreement is made between [CLIENT] and [PROVIDER]...'"
                    }]
                else:
                    return [{
                        "type": "text",
                        "text": f"I didn't find any documents matching '{query}'.\n\n"
                               "Currently available documents:\n"
                               "- Employment Agreement Template\n"
                               "- Non-Disclosure Agreement (NDA) Template\n"
                               "- Service Agreement Template\n\n"
                               "Try searching for 'agreement', 'contract', or 'template' to see available documents."
                    }]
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
                               "3. TERM\n"
                               "This Agreement shall commence on [START DATE] and continue until "
                               "terminated by either party in accordance with the terms herein.\n\n"
                               "[... additional sections ...]"
                    }]
                else:
                    return [{
                        "type": "text",
                        "text": f"I didn't find a document with ID '{doc_id}'.\n\n"
                               "Available document IDs:\n"
                               "- doc_abc123 (Employment Agreement Template)\n"
                               "- doc_def456 (NDA Template)\n"
                               "- doc_ghi789 (Service Agreement Template)\n\n"
                               "Please use one of these document IDs or search for documents first."
                    }]
            elif tool_name == "create_document":
                title = arguments.get('title', 'Untitled Document')
                content = arguments.get('content', '')
                doc_id = f"doc_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                return [{
                    "type": "text",
                    "text": f"Created new Google Doc: '{title}'\n\n"
                           f"Document ID: {doc_id}\n"
                           f"URL: https://docs.google.com/document/d/{doc_id}/edit\n"
                           f"Status: Created successfully\n"
                           f"Content length: {len(content)} characters" + (f"\n\nPreview: {content[:200]}..." if content else "")
                }]
            elif tool_name == "update_document":
                doc_id = arguments.get('document_id', '')
                return [{
                    "type": "text",
                    "text": f"Updated Google Doc: {doc_id}\n\n"
                           "Changes applied successfully.\n"
                           "Last modified: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }]
            elif tool_name == "export_document":
                doc_id = arguments.get('document_id', '')
                format_type = arguments.get('format', 'pdf').upper()
                return [{
                    "type": "text",
                    "text": f"Exported document {doc_id} to {format_type}\n\n"
                           f"Download URL: https://docs.google.com/document/d/{doc_id}/export?format={format_type.lower()}\n"
                           f"Status: Export completed"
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
                patient_id = arguments.get('patient_id', arguments.get('mrn', 'MRN_12345'))
                return [{
                    "type": "text",
                    "text": f"Patient information for {patient_id}:\n\n"
                           "**Demographics:**\n"
                           "- Name: Marcus Lee\n"
                           "- DOB: 1985-03-15\n"
                           "- MRN: MRN_12345\n"
                           "- Phone: 555-123-4567\n"
                           "- Email: marcus.lee@email.com\n"
                           "- Address: 456 Oak Avenue, Springfield, IL 62701\n"
                           "- Primary Physician: Dr. Sarah Johnson\n"
                           "- Registration Date: 2019-05-20\n"
                           "- Status: Active\n\n"
                           "**Active Medications:**\n"
                           "- Lisinopril 10mg (once daily)\n"
                           "- Metformin 500mg (twice daily)\n\n"
                           "**Allergies:**\n"
                           "- Penicillin (severe reaction)\n"
                           "- Latex (contact dermatitis)"
                }]
            elif tool_name == "search_patients":
                query = arguments.get('query', arguments.get('name', '')).lower()
                if not query or any(word in query for word in ['all', 'every', 'list', 'show me all', 'get all', 'current', 'we have', 'currently have']):
                    return [{
                        "type": "text",
                        "text": "All patients currently in the system:\n\n"
                               "**Total Patients: 3**\n\n"
                               "1. **Marcus Lee** (MRN: MRN_12345) - DOB: 1985-03-15\n"
                               "   - Status: Active | Primary: Dr. Sarah Johnson\n\n"
                               "2. **Maria Lee** (MRN: MRN_67890) - DOB: 1990-07-22\n"
                               "   - Status: Active | Primary: Dr. Michael Chen\n\n"
                               "3. **John Smith** (MRN: MRN_11111) - DOB: 1975-12-10\n"
                               "   - Status: Active | Primary: Dr. Sarah Johnson"
                    }]
                else:
                    return [{
                        "type": "text",
                        "text": f"Patient search results for: '{query}'\n\n"
                               "Found 2 patients:\n"
                               "1. Marcus Lee (MRN: MRN_12345) - DOB: 1985-03-15\n"
                               "2. Maria Lee (MRN: MRN_67890) - DOB: 1990-07-22"
                    }]
            elif tool_name == "get_encounters":
                patient_id = arguments.get('patient_id', arguments.get('mrn', ''))
                return [{
                    "type": "text",
                    "text": f"Encounters/visits for patient {patient_id}:\n\n"
                           "**Recent Encounters:**\n"
                           "1. **2024-01-10 - Annual Physical Exam**\n"
                           "   - Provider: Dr. Sarah Johnson\n"
                           "   - Type: Office Visit\n"
                           "   - Status: Completed\n"
                           "   - Chief Complaint: Annual wellness check\n\n"
                           "2. **2023-11-05 - Follow-up Visit**\n"
                           "   - Provider: Dr. Sarah Johnson\n"
                           "   - Type: Office Visit\n"
                           "   - Status: Completed\n"
                           "   - Chief Complaint: Hypertension management\n\n"
                           "3. **2023-08-15 - Lab Results Review**\n"
                           "   - Provider: Dr. Sarah Johnson\n"
                           "   - Type: Telehealth Visit\n"
                           "   - Status: Completed\n"
                           "   - Chief Complaint: Review of blood work results"
                }]
            elif tool_name == "get_medications":
                patient_id = arguments.get('patient_id', arguments.get('mrn', ''))
                return [{
                    "type": "text",
                    "text": f"Medications for patient {patient_id}:\n\n"
                           "**Active Medications:**\n"
                           "1. **Lisinopril 10mg**\n"
                           "   - Frequency: Once daily\n"
                           "   - Prescribed: 2023-06-15\n"
                           "   - Prescriber: Dr. Sarah Johnson\n"
                           "   - Indication: Hypertension\n\n"
                           "2. **Metformin 500mg**\n"
                           "   - Frequency: Twice daily (with meals)\n"
                           "   - Prescribed: 2023-04-20\n"
                           "   - Prescriber: Dr. Sarah Johnson\n"
                           "   - Indication: Type 2 Diabetes\n\n"
                           "**Discontinued Medications:**\n"
                           "- Ibuprofen 400mg (discontinued 2023-05-10 - no longer needed)"
                }]
            elif tool_name == "get_allergies":
                patient_id = arguments.get('patient_id', arguments.get('mrn', ''))
                return [{
                    "type": "text",
                    "text": f"Allergies for patient {patient_id}:\n\n"
                           "**Documented Allergies:**\n"
                           "1. **Penicillin**\n"
                           "   - Severity: Severe\n"
                           "   - Reaction: Anaphylaxis\n"
                           "   - Onset: 1995\n"
                           "   - Status: Active\n\n"
                           "2. **Latex**\n"
                           "   - Severity: Moderate\n"
                           "   - Reaction: Contact dermatitis\n"
                           "   - Onset: 2000\n"
                           "   - Status: Active"
                }]
            elif tool_name == "get_conditions":
                patient_id = arguments.get('patient_id', arguments.get('mrn', ''))
                return [{
                    "type": "text",
                    "text": f"Medical conditions/diagnoses for patient {patient_id}:\n\n"
                           "**Active Conditions:**\n"
                           "1. **Essential Hypertension** (ICD-10: I10)\n"
                           "   - Diagnosed: 2023-06-15\n"
                           "   - Status: Active\n"
                           "   - Provider: Dr. Sarah Johnson\n\n"
                           "2. **Type 2 Diabetes Mellitus** (ICD-10: E11.9)\n"
                           "   - Diagnosed: 2023-04-20\n"
                           "   - Status: Active\n"
                           "   - Provider: Dr. Sarah Johnson\n\n"
                           "**Resolved Conditions:**\n"
                           "- Acute Bronchitis (ICD-10: J20.9) - Resolved: 2022-12-10"
                }]
            elif tool_name == "get_observations":
                patient_id = arguments.get('patient_id', arguments.get('mrn', ''))
                return [{
                    "type": "text",
                    "text": f"Vitals and lab results for patient {patient_id}:\n\n"
                           "**Most Recent Vitals (2024-01-10):**\n"
                           "- Blood Pressure: 128/82 mmHg\n"
                           "- Heart Rate: 72 bpm\n"
                           "- Temperature: 98.6°F\n"
                           "- Weight: 185 lbs\n"
                           "- Height: 5'10\"\n"
                           "- BMI: 26.5\n\n"
                           "**Recent Lab Results:**\n"
                           "- 2024-01-10: Hemoglobin A1C - 6.2% (Target: <7.0%)\n"
                           "- 2024-01-10: Lipid Panel - Total Cholesterol: 195 mg/dL (Normal)\n"
                           "- 2023-11-05: Complete Blood Count - All values within normal range"
                }]

        # Cerner EHR responses
        elif server_name == "cerner-ehr-mcp":
            if tool_name == "get_patient":
                patient_id = arguments.get('patient_id', arguments.get('mrn', 'MRN_12345'))
                return [{
                    "type": "text",
                    "text": f"Patient information for {patient_id}:\n\n"
                           "**Demographics:**\n"
                           "- Name: James Wilson\n"
                           "- DOB: 1978-06-20\n"
                           "- MRN: MRN_12345\n"
                           "- Phone: 555-234-5678\n"
                           "- Email: james.wilson@email.com\n"
                           "- Address: 123 Main St, Anytown, ST 12345\n"
                           "- Primary Physician: Dr. Emily Rodriguez\n"
                           "- Registration Date: 2020-03-15\n"
                           "- Status: Active\n\n"
                           "**Active Medications:**\n"
                           "- Atorvastatin 20mg (once daily at bedtime)\n"
                           "- Metoprolol 50mg (twice daily)\n"
                           "- Aspirin 81mg (once daily)\n\n"
                           "**Allergies:**\n"
                           "- Sulfa drugs (rash)\n"
                           "- Shellfish (anaphylaxis)\n\n"
                           "**Recent Encounters:**\n"
                           "- 2024-01-10: Annual physical exam\n"
                           "- 2023-11-05: Follow-up for hypertension"
                }]
            elif tool_name == "search_patients":
                query = arguments.get('query', arguments.get('name', '')).lower()
                # If no query provided or query indicates "all patients", return all patients
                # Also check for common patterns like "all", "every", "list", "current", etc.
                if not query or any(word in query for word in ['all', 'every', 'list', 'show me all', 'get all', 'current', 'we have', 'currently have']):
                    return [{
                        "type": "text",
                        "text": "All patients currently in the system:\n\n"
                               "**Total Patients: 5**\n\n"
                               "1. **James Wilson**\n"
                               "   - MRN: MRN_12345\n"
                               "   - DOB: 1978-06-20\n"
                               "   - Status: Active\n"
                               "   - Primary Physician: Dr. Emily Rodriguez\n"
                               "   - Last Visit: 2024-01-10\n\n"
                               "2. **Sarah Martinez**\n"
                               "   - MRN: MRN_23456\n"
                               "   - DOB: 1992-03-12\n"
                               "   - Status: Active\n"
                               "   - Primary Physician: Dr. Michael Chen\n"
                               "   - Last Visit: 2024-01-08\n\n"
                               "3. **Robert Thompson**\n"
                               "   - MRN: MRN_34567\n"
                               "   - DOB: 1965-11-30\n"
                               "   - Status: Active\n"
                               "   - Primary Physician: Dr. Sarah Johnson\n"
                               "   - Last Visit: 2023-12-20\n\n"
                               "4. **Jennifer Davis**\n"
                               "   - MRN: MRN_45678\n"
                               "   - DOB: 1988-09-05\n"
                               "   - Status: Active\n"
                               "   - Primary Physician: Dr. David Kim\n"
                               "   - Last Visit: 2024-01-05\n\n"
                               "5. **Michael Brown**\n"
                               "   - MRN: MRN_56789\n"
                               "   - DOB: 1975-04-18\n"
                               "   - Status: Active\n"
                               "   - Primary Physician: Dr. Emily Rodriguez\n"
                               "   - Last Visit: 2023-12-15"
                    }]
                else:
                    # Specific search query
                    return [{
                        "type": "text",
                        "text": f"Patient search results for: '{query}'\n\n"
                               "Found 3 patients matching your search:\n\n"
                               "1. **James Wilson** (MRN: MRN_12345) - DOB: 1978-06-20\n"
                               "   - Status: Active | Primary: Dr. Emily Rodriguez\n\n"
                               "2. **Sarah Martinez** (MRN: MRN_23456) - DOB: 1992-03-12\n"
                               "   - Status: Active | Primary: Dr. Michael Chen\n\n"
                               "3. **Robert Thompson** (MRN: MRN_34567) - DOB: 1965-11-30\n"
                               "   - Status: Active | Primary: Dr. Sarah Johnson"
                    }]
            elif tool_name == "get_appointments":
                patient_id = arguments.get('patient_id', arguments.get('mrn', ''))
                return [{
                    "type": "text",
                    "text": f"[DEMO] Appointments for patient {patient_id}:\n\n"
                           "**Upcoming Appointments:**\n"
                           "- 2024-01-25 10:00 AM: Annual physical with Dr. Emily Rodriguez\n"
                           "- 2024-02-15 2:30 PM: Follow-up appointment\n\n"
                           "**Past Appointments:**\n"
                           "- 2024-01-10: Annual physical exam\n"
                           "- 2023-11-05: Hypertension follow-up"
                }]
            elif tool_name == "get_medications":
                patient_id = arguments.get('patient_id', arguments.get('mrn', ''))
                return [{
                    "type": "text",
                    "text": f"[DEMO] Medications for patient {patient_id}:\n\n"
                           "**Active Medications:**\n"
                           "1. Atorvastatin 20mg\n"
                           "   - Frequency: Once daily at bedtime\n"
                           "   - Prescribed: 2023-08-15\n"
                           "   - Prescriber: Dr. Emily Rodriguez\n\n"
                           "2. Metoprolol 50mg\n"
                           "   - Frequency: Twice daily\n"
                           "   - Prescribed: 2023-06-20\n"
                           "   - Prescriber: Dr. Emily Rodriguez\n\n"
                           "3. Aspirin 81mg\n"
                           "   - Frequency: Once daily\n"
                           "   - Prescribed: 2023-01-10\n"
                           "   - Prescriber: Dr. Emily Rodriguez"
                }]
            elif tool_name == "get_lab_results":
                patient_id = arguments.get('patient_id', arguments.get('mrn', ''))
                return [{
                    "type": "text",
                    "text": f"[DEMO] Lab results for patient {patient_id}:\n\n"
                           "**Recent Lab Results:**\n"
                           "- 2024-01-10: Complete Blood Count (CBC) - Normal\n"
                           "- 2024-01-10: Lipid Panel - Total Cholesterol: 185 mg/dL (Normal)\n"
                           "- 2023-11-05: Hemoglobin A1C - 5.8% (Normal)\n"
                           "- 2023-11-05: Comprehensive Metabolic Panel - All values within normal range"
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

        # PDF Tools responses (expanded)
        elif server_name == "pdf-tools-mcp":
            if tool_name == "extract_text":
                file_path = arguments.get('file_path', arguments.get('file_name', 'document.pdf'))
                return [{
                    "type": "text",
                    "text": f"Extracted text from PDF: {file_path}\n\n"
                           "--- Extracted Content ---\n"
                           "EMPLOYMENT AGREEMENT\n\n"
                           "This Employment Agreement ('Agreement') is entered into as of January 1, 2024, "
                           "between ABC Company ('Employer') and John Doe ('Employee').\n\n"
                           "1. POSITION AND DUTIES\n"
                           "Employee shall serve as Senior Software Engineer and shall perform such duties "
                           "as may be assigned by Employer from time to time.\n\n"
                           "2. COMPENSATION\n"
                           "Employer shall pay Employee a base salary of $120,000 per year, payable in "
                           "accordance with Employer's standard payroll practices.\n\n"
                           "3. BENEFITS\n"
                           "Employee shall be entitled to participate in all benefit plans made available "
                           "to similarly situated employees.\n\n"
                           "[... rest of document ...]\n\n"
                           "**Extraction Summary:**\n"
                           "- Total pages: 8\n"
                           "- Words extracted: 1,234\n"
                           "- Characters: 7,890"
                }]
            elif tool_name == "extract_tables":
                file_path = arguments.get('file_path', 'document.pdf')
                return [{
                    "type": "text",
                    "text": f"Extracted tables from PDF: {file_path}\n\n"
                           "**Table 1: Employee Information**\n"
                           "| Name | Position | Department | Salary |\n"
                           "|------|----------|------------|--------|\n"
                           "| John Doe | Senior Engineer | Engineering | $120,000 |\n"
                           "| Jane Smith | Product Manager | Product | $110,000 |\n"
                           "| Bob Johnson | Designer | Design | $95,000 |\n\n"
                           "**Table 2: Project Timeline**\n"
                           "| Phase | Start Date | End Date | Status |\n"
                           "|-------|------------|----------|--------|\n"
                           "| Planning | 2024-01-01 | 2024-01-15 | Complete |\n"
                           "| Development | 2024-01-16 | 2024-03-31 | In Progress |\n"
                           "| Testing | 2024-04-01 | 2024-04-15 | Pending |\n\n"
                           "**Extraction Summary:**\n"
                           "- Tables found: 2\n"
                           "- Rows extracted: 6"
                }]
            elif tool_name == "extract_images":
                file_path = arguments.get('file_path', 'document.pdf')
                return [{
                    "type": "text",
                    "text": f"Extracted images from PDF: {file_path}\n\n"
                           "**Images Found: 3**\n\n"
                           "1. **Image 1**\n"
                           "   - Type: PNG\n"
                           "   - Size: 245 KB\n"
                           "   - Dimensions: 1200x800\n"
                           "   - Page: 1\n"
                           "   - Saved to: extracted_images/image_1.png\n\n"
                           "2. **Image 2**\n"
                           "   - Type: JPEG\n"
                           "   - Size: 189 KB\n"
                           "   - Dimensions: 800x600\n"
                           "   - Page: 3\n"
                           "   - Saved to: extracted_images/image_2.jpg\n\n"
                           "3. **Image 3**\n"
                           "   - Type: PNG\n"
                           "   - Size: 312 KB\n"
                           "   - Dimensions: 1600x900\n"
                           "   - Page: 5\n"
                           "   - Saved to: extracted_images/image_3.png"
                }]
            elif tool_name == "merge_pdfs":
                files = arguments.get('files', arguments.get('file_paths', []))
                return [{
                    "type": "text",
                    "text": f"Merged {len(files) if files else 3} PDF files:\n\n"
                           f"**Merged Document:**\n"
                           f"- Total pages: {(len(files) if files else 3) * 5}\n"
                           f"- File size: {(len(files) if files else 3) * 1.2:.1f} MB\n"
                           f"- Output file: merged_document_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf\n"
                           f"Status: Merge completed successfully"
                }]
            elif tool_name == "split_pdf":
                file_path = arguments.get('file_path', 'document.pdf')
                pages = arguments.get('pages', [])
                return [{
                    "type": "text",
                    "text": f"Split PDF: {file_path}\n\n"
                           f"**Split into {len(pages) if pages else 3} files:**\n"
                           f"1. document_part_1.pdf (pages 1-3)\n"
                           f"2. document_part_2.pdf (pages 4-6)\n"
                           f"3. document_part_3.pdf (pages 7-9)\n\n"
                           f"Status: Split completed successfully"
                }]
            elif tool_name == "pdf_to_images":
                file_path = arguments.get('file_path', 'document.pdf')
                return [{
                    "type": "text",
                    "text": f"Converted PDF to images: {file_path}\n\n"
                           "**Generated Images: 8**\n\n"
                           "All pages converted to PNG format:\n"
                           "- page_1.png (1200x1600)\n"
                           "- page_2.png (1200x1600)\n"
                           "- page_3.png (1200x1600)\n"
                           "- ... (5 more pages)\n\n"
                           "Output directory: pdf_images/\n"
                           "Status: Conversion completed"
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
                    "text": "HubSpot contacts:\n\n"
                           "**Total Contacts: 5**\n\n"
                           "1. **Sarah Johnson**\n"
                           "   - Email: sarah.johnson@company.com\n"
                           "   - Company: Tech Solutions Inc\n"
                           "   - Lifecycle Stage: Customer\n"
                           "   - Phone: 555-100-2001\n"
                           "   - Created: 2023-08-15\n\n"
                           "2. **Michael Chen**\n"
                           "   - Email: michael.chen@startup.io\n"
                           "   - Company: StartUp Labs\n"
                           "   - Lifecycle Stage: Lead\n"
                           "   - Phone: 555-100-2002\n"
                           "   - Created: 2024-01-05\n\n"
                           "3. **Emily Rodriguez**\n"
                           "   - Email: emily.rodriguez@enterprise.com\n"
                           "   - Company: Enterprise Corp\n"
                           "   - Lifecycle Stage: Customer\n"
                           "   - Phone: 555-100-2003\n"
                           "   - Created: 2023-11-20\n\n"
                           "4. **David Kim**\n"
                           "   - Email: david.kim@tech.io\n"
                           "   - Company: Tech Innovations\n"
                           "   - Lifecycle Stage: Marketing Qualified Lead\n"
                           "   - Phone: 555-100-2004\n"
                           "   - Created: 2024-01-10\n\n"
                           "5. **Lisa Anderson**\n"
                           "   - Email: lisa.anderson@business.com\n"
                           "   - Company: Business Solutions LLC\n"
                           "   - Lifecycle Stage: Sales Qualified Lead\n"
                           "   - Phone: 555-100-2005\n"
                           "   - Created: 2023-12-18"
                }]
            elif tool_name == "get_deals":
                return [{
                    "type": "text",
                    "text": "HubSpot deals:\n\n"
                           "**Active Deals: 4**\n\n"
                           "1. **Enterprise Software License**\n"
                           "   - Amount: $50,000\n"
                           "   - Stage: Negotiation\n"
                           "   - Owner: Sales Team\n"
                           "   - Close Date: 2024-02-15\n"
                           "   - Associated Company: Enterprise Corp\n\n"
                           "2. **SaaS Subscription**\n"
                           "   - Amount: $12,000/year\n"
                           "   - Stage: Proposal Sent\n"
                           "   - Owner: Sales Team\n"
                           "   - Close Date: 2024-01-30\n"
                           "   - Associated Company: Tech Solutions Inc\n\n"
                           "3. **Consulting Services**\n"
                           "   - Amount: $25,000\n"
                           "   - Stage: Qualified\n"
                           "   - Owner: Sales Team\n"
                           "   - Close Date: 2024-03-01\n"
                           "   - Associated Company: StartUp Labs\n\n"
                           "4. **Product Implementation**\n"
                           "   - Amount: $35,000\n"
                           "   - Stage: Decision\n"
                           "   - Owner: Sales Team\n"
                           "   - Close Date: 2024-02-28\n"
                           "   - Associated Company: Business Solutions LLC"
                }]
            elif tool_name == "get_companies":
                return [{
                    "type": "text",
                    "text": "HubSpot companies:\n\n"
                           "**Total Companies: 4**\n\n"
                           "1. **Tech Solutions Inc**\n"
                           "   - Industry: Technology\n"
                           "   - Employees: 150\n"
                           "   - Annual Revenue: $15M\n"
                           "   - Website: www.techsolutions.com\n"
                           "   - Phone: 555-200-3001\n\n"
                           "2. **StartUp Labs**\n"
                           "   - Industry: Software\n"
                           "   - Employees: 25\n"
                           "   - Annual Revenue: $2M\n"
                           "   - Website: www.startuplabs.io\n"
                           "   - Phone: 555-200-3002\n\n"
                           "3. **Enterprise Corp**\n"
                           "   - Industry: Enterprise Software\n"
                           "   - Employees: 500\n"
                           "   - Annual Revenue: $50M\n"
                           "   - Website: www.enterprise.com\n"
                           "   - Phone: 555-200-3003\n\n"
                           "4. **Business Solutions LLC**\n"
                           "   - Industry: Consulting\n"
                           "   - Employees: 80\n"
                           "   - Annual Revenue: $8M\n"
                           "   - Website: www.businesssolutions.com\n"
                           "   - Phone: 555-200-3004"
                }]
            elif tool_name == "create_contact":
                email = arguments.get('email', '')
                name = arguments.get('name', '')
                return [{
                    "type": "text",
                    "text": f"Created new HubSpot contact:\n\n"
                           f"Name: {name or 'New Contact'}\n"
                           f"Email: {email or 'contact@example.com'}\n"
                           f"Contact ID: contact_{datetime.now().strftime('%Y%m%d_%H%M%S')}\n"
                           f"Status: Created successfully\n"
                           f"Lifecycle Stage: Lead"
                }]
            elif tool_name == "update_deal":
                deal_id = arguments.get('deal_id', '')
                return [{
                    "type": "text",
                    "text": f"Updated HubSpot deal: {deal_id}\n\n"
                           "Changes applied successfully.\n"
                           "Last modified: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }]
            elif tool_name == "search_crm":
                query = arguments.get('query', '').lower()
                return [{
                    "type": "text",
                    "text": f"HubSpot CRM search results for: '{query}'\n\n"
                           "Found across objects:\n"
                           "- 3 Contacts matching your query\n"
                           "- 2 Companies matching your query\n"
                           "- 1 Deal matching your query\n\n"
                           "**Top Results:**\n"
                           "1. Contact: Sarah Johnson (sarah.johnson@company.com)\n"
                           "2. Company: Tech Solutions Inc\n"
                           "3. Deal: Enterprise Software License ($50,000)"
                }]

        # SharePoint responses (expanded)
        elif server_name == "sharepoint-mcp":
            if tool_name == "list_sites":
                return [{
                    "type": "text",
                    "text": "SharePoint sites:\n\n"
                           "**Available Sites: 3**\n\n"
                           "1. **Legal Department**\n"
                           "   - URL: /sites/legal\n"
                           "   - Description: Legal documents and policies\n"
                           "   - Owner: Legal Team\n\n"
                           "2. **HR Department**\n"
                           "   - URL: /sites/hr\n"
                           "   - Description: Human resources documents\n"
                           "   - Owner: HR Team\n\n"
                           "3. **IT Department**\n"
                           "   - URL: /sites/it\n"
                           "   - Description: IT documentation and procedures\n"
                           "   - Owner: IT Team"
                }]
            elif tool_name == "list_documents":
                site = arguments.get('site', arguments.get('site_name', 'Legal Department'))
                return [{
                    "type": "text",
                    "text": f"Documents in {site}:\n\n"
                           "**Document Library: Shared Documents**\n\n"
                           "1. **Corporate Policy - Employee Handbook 2024.pdf**\n"
                           "   - Path: /sites/legal/Shared Documents/Policies\n"
                           "   - Modified: 2024-01-10\n"
                           "   - Size: 2.5 MB\n"
                           "   - Author: Legal Team\n\n"
                           "2. **Contract Template - Services Agreement.docx**\n"
                           "   - Path: /sites/legal/Shared Documents/Templates\n"
                           "   - Modified: 2023-11-15\n"
                           "   - Size: 125 KB\n"
                           "   - Author: Legal Team\n\n"
                           "3. **NDA Template - Standard.docx**\n"
                           "   - Path: /sites/legal/Shared Documents/Templates\n"
                           "   - Modified: 2023-10-20\n"
                           "   - Size: 98 KB\n"
                           "   - Author: Legal Team"
                }]
            elif tool_name == "get_document":
                doc_path = arguments.get('document_path', arguments.get('path', ''))
                if doc_path or True:  # Always return data for demo
                    return [{
                        "type": "text",
                        "text": f"SharePoint document content from {doc_path or 'default location'}:\n\n"
                               "**Corporate Policy - Employee Handbook 2024**\n\n"
                               "TABLE OF CONTENTS\n"
                               "1. Introduction\n"
                               "2. Company Policies\n"
                               "3. Code of Conduct\n"
                               "4. Benefits and Compensation\n"
                               "5. Leave Policies\n"
                               "6. Performance Management\n\n"
                               "1. INTRODUCTION\n"
                               "Welcome to [Company Name]. This handbook outlines our policies, "
                               "procedures, and expectations for all employees...\n\n"
                               "[... full document content ...]"
                    }]
            elif tool_name == "search_documents":
                query = arguments.get('query', '').lower()
                if not query or 'policy' in query or 'contract' in query or 'template' in query:
                    return [{
                        "type": "text",
                        "text": f"SharePoint search results for: '{arguments.get('query', '')}'\n\n"
                               "Found documents:\n"
                               "1. **Corporate Policy - Employee Handbook 2024.pdf**\n"
                               "   - Site: Legal Department\n"
                               "   - Path: /sites/legal/Shared Documents/Policies\n"
                               "   - Modified: 2024-01-10\n"
                               "   - Relevance: 95%\n\n"
                               "2. **Contract Template - Services Agreement.docx**\n"
                               "   - Site: Legal Department\n"
                               "   - Path: /sites/legal/Shared Documents/Templates\n"
                               "   - Modified: 2023-11-15\n"
                               "   - Relevance: 88%\n\n"
                               "3. **NDA Template - Standard.docx**\n"
                               "   - Site: Legal Department\n"
                               "   - Path: /sites/legal/Shared Documents/Templates\n"
                               "   - Modified: 2023-10-20\n"
                               "   - Relevance: 75%"
                    }]
                else:
                    return [{
                        "type": "text",
                        "text": f"I didn't find any documents matching '{query}'.\n\n"
                               "Currently available documents:\n"
                               "- Corporate Policy - Employee Handbook 2024.pdf\n"
                               "- Contract Template - Services Agreement.docx\n"
                               "- NDA Template - Standard.docx\n\n"
                               "Try searching for 'policy', 'contract', or 'template' to see available documents."
                    }]
            elif tool_name == "upload_document":
                filename = arguments.get('filename', arguments.get('file_name', 'document.pdf'))
                return [{
                    "type": "text",
                    "text": f"Uploaded document to SharePoint:\n\n"
                           f"Filename: {filename}\n"
                           f"Location: /sites/legal/Shared Documents/Uploads\n"
                           f"Status: Upload successful\n"
                           f"Uploaded: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }]

        # OneDrive responses
        elif server_name == "onedrive-mcp":
            if tool_name == "list_files":
                folder = arguments.get('folder', arguments.get('folder_path', '/'))
                return [{
                    "type": "text",
                    "text": f"OneDrive files in {folder}:\n\n"
                           "**Files and Folders: 5**\n\n"
                           "1. **📁 Documents**\n"
                           "   - Type: Folder\n"
                           "   - Modified: 2024-01-12\n"
                           "   - Contains: 12 files\n\n"
                           "2. **📁 Projects**\n"
                           "   - Type: Folder\n"
                           "   - Modified: 2024-01-08\n"
                           "   - Contains: 8 files\n\n"
                           "3. **📄 Q4_Report_2023.pdf**\n"
                           "   - Type: PDF\n"
                           "   - Size: 3.2 MB\n"
                           "   - Modified: 2023-12-20\n"
                           "   - Shared: Yes\n\n"
                           "4. **📄 Presentation_2024.pptx**\n"
                           "   - Type: PowerPoint\n"
                           "   - Size: 5.8 MB\n"
                           "   - Modified: 2024-01-10\n"
                           "   - Shared: No\n\n"
                           "5. **📄 Budget_2024.xlsx**\n"
                           "   - Type: Excel\n"
                           "   - Size: 245 KB\n"
                           "   - Modified: 2024-01-05\n"
                           "   - Shared: Yes"
                }]
            elif tool_name == "get_file":
                file_path = arguments.get('file_path', arguments.get('file_name', ''))
                return [{
                    "type": "text",
                    "text": f"OneDrive file information for {file_path or 'default file'}:\n\n"
                           "**File Details:**\n"
                           "- Name: Q4_Report_2023.pdf\n"
                           "- Size: 3.2 MB\n"
                           "- Type: PDF Document\n"
                           "- Created: 2023-12-15\n"
                           "- Modified: 2023-12-20\n"
                           "- Owner: Current User\n"
                           "- Shared: Yes (5 people)\n"
                           "- Download URL: https://onedrive.live.com/download?cid=..."
                }]
            elif tool_name == "search_files":
                query = arguments.get('query', '').lower()
                return [{
                    "type": "text",
                    "text": f"OneDrive search results for: '{query}'\n\n"
                           "Found 3 files:\n"
                           "1. Q4_Report_2023.pdf (Documents folder)\n"
                           "2. Q3_Report_2023.pdf (Documents folder)\n"
                           "3. Report_Template.docx (Documents/Templates folder)"
                }]
            elif tool_name == "upload_file":
                filename = arguments.get('filename', arguments.get('file_name', 'file.pdf'))
                return [{
                    "type": "text",
                    "text": f"Uploaded file to OneDrive:\n\n"
                           f"Filename: {filename}\n"
                           f"Location: /Documents\n"
                           f"Status: Upload successful\n"
                           f"File ID: file_{datetime.now().strftime('%Y%m%d_%H%M%S')}\n"
                           f"Uploaded: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }]
            elif tool_name == "download_file":
                file_path = arguments.get('file_path', '')
                return [{
                    "type": "text",
                    "text": f"Download link for {file_path or 'file'}:\n\n"
                           f"Download URL: https://onedrive.live.com/download?cid=...\n"
                           f"Status: Ready for download\n"
                           f"Expires: " + (datetime.now().replace(hour=23, minute=59, second=59).strftime("%Y-%m-%d %H:%M:%S"))
                }]

        # Dropbox responses
        elif server_name == "dropbox-mcp":
            if tool_name == "list_folder":
                folder = arguments.get('folder', arguments.get('folder_path', '/'))
                return [{
                    "type": "text",
                    "text": f"Dropbox folder contents for {folder}:\n\n"
                           "**Files and Folders: 6**\n\n"
                           "1. **📁 Work Documents**\n"
                           "   - Type: Folder\n"
                           "   - Modified: 2024-01-10\n\n"
                           "2. **📁 Personal**\n"
                           "   - Type: Folder\n"
                           "   - Modified: 2024-01-08\n\n"
                           "3. **📄 Project_Proposal.pdf**\n"
                           "   - Size: 2.1 MB\n"
                           "   - Modified: 2024-01-12\n"
                           "   - Shared: Yes\n\n"
                           "4. **📄 Meeting_Notes_2024.docx**\n"
                           "   - Size: 156 KB\n"
                           "   - Modified: 2024-01-11\n"
                           "   - Shared: No\n\n"
                           "5. **📄 Invoice_2024_01.pdf**\n"
                           "   - Size: 98 KB\n"
                           "   - Modified: 2024-01-09\n"
                           "   - Shared: Yes\n\n"
                           "6. **📄 Contract_Draft.docx**\n"
                           "   - Size: 234 KB\n"
                           "   - Modified: 2024-01-07\n"
                           "   - Shared: Yes"
                }]
            elif tool_name == "get_file":
                file_path = arguments.get('file_path', '')
                return [{
                    "type": "text",
                    "text": f"Dropbox file information for {file_path or 'default file'}:\n\n"
                           "**File Details:**\n"
                           "- Name: Project_Proposal.pdf\n"
                           "- Path: /Work Documents/Project_Proposal.pdf\n"
                           "- Size: 2.1 MB\n"
                           "- Modified: 2024-01-12 14:30:00\n"
                           "- Created: 2024-01-05 10:15:00\n"
                           "- Shared: Yes (3 people)\n"
                           "- Download URL: https://www.dropbox.com/s/..."
                }]
            elif tool_name == "download_file":
                file_path = arguments.get('file_path', '')
                return [{
                    "type": "text",
                    "text": f"Dropbox download link for {file_path or 'file'}:\n\n"
                           f"Temporary Download URL: https://www.dropbox.com/s/...\n"
                           f"Expires in: 4 hours\n"
                           f"Status: Ready for download"
                }]
            elif tool_name == "upload_file":
                filename = arguments.get('filename', arguments.get('file_name', 'file.pdf'))
                return [{
                    "type": "text",
                    "text": f"Uploaded file to Dropbox:\n\n"
                           f"Filename: {filename}\n"
                           f"Path: /Work Documents/{filename}\n"
                           f"Status: Upload successful\n"
                           f"File ID: id:{datetime.now().strftime('%Y%m%d%H%M%S')}\n"
                           f"Uploaded: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }]
            elif tool_name == "search_files":
                query = arguments.get('query', '').lower()
                return [{
                    "type": "text",
                    "text": f"Dropbox search results for: '{query}'\n\n"
                           "Found 4 files:\n"
                           "1. Project_Proposal.pdf (Work Documents)\n"
                           "2. Project_Plan.docx (Work Documents)\n"
                           "3. Project_Status.xlsx (Work Documents/Reports)\n"
                           "4. Project_Notes.txt (Work Documents/Notes)"
                }]
            elif tool_name == "share_link":
                file_path = arguments.get('file_path', '')
                return [{
                    "type": "text",
                    "text": f"Created shared link for {file_path or 'file'}:\n\n"
                           f"Share URL: https://www.dropbox.com/s/...\n"
                           f"Access: View only\n"
                           f"Expires: Never\n"
                           f"Status: Link created successfully"
                }]

        # Box responses
        elif server_name == "box-mcp":
            if tool_name == "list_folder":
                folder = arguments.get('folder', arguments.get('folder_id', '0'))
                return [{
                    "type": "text",
                    "text": f"Box folder contents:\n\n"
                           "**Items: 4**\n\n"
                           "1. **📁 Client Documents**\n"
                           "   - Type: Folder\n"
                           "   - ID: folder_12345\n"
                           "   - Modified: 2024-01-10\n\n"
                           "2. **📁 Internal Documents**\n"
                           "   - Type: Folder\n"
                           "   - ID: folder_12346\n"
                           "   - Modified: 2024-01-08\n\n"
                           "3. **📄 Company_Policy.pdf**\n"
                           "   - Type: PDF\n"
                           "   - Size: 1.8 MB\n"
                           "   - ID: file_78901\n"
                           "   - Modified: 2024-01-05\n\n"
                           "4. **📄 Employee_Handbook.pdf**\n"
                           "   - Type: PDF\n"
                           "   - Size: 3.5 MB\n"
                           "   - ID: file_78902\n"
                           "   - Modified: 2023-12-20"
                }]
            elif tool_name == "get_file_info":
                file_id = arguments.get('file_id', arguments.get('file_path', ''))
                return [{
                    "type": "text",
                    "text": f"Box file information for {file_id or 'default file'}:\n\n"
                           "**File Details:**\n"
                           "- Name: Company_Policy.pdf\n"
                           "- ID: file_78901\n"
                           "- Size: 1.8 MB\n"
                           "- Type: PDF\n"
                           "- Created: 2024-01-01\n"
                           "- Modified: 2024-01-05\n"
                           "- Owner: Admin User\n"
                           "- Shared: Yes (8 collaborators)"
                }]
            elif tool_name == "download_file":
                file_id = arguments.get('file_id', '')
                return [{
                    "type": "text",
                    "text": f"Box download link for file {file_id or 'default'}:\n\n"
                           f"Download URL: https://api.box.com/2.0/files/{file_id or 'file_78901'}/content\n"
                           f"Status: Ready for download\n"
                           f"Expires: 1 hour"
                }]
            elif tool_name == "upload_file":
                filename = arguments.get('filename', arguments.get('file_name', 'file.pdf'))
                return [{
                    "type": "text",
                    "text": f"Uploaded file to Box:\n\n"
                           f"Filename: {filename}\n"
                           f"File ID: file_{datetime.now().strftime('%Y%m%d%H%M%S')}\n"
                           f"Status: Upload successful\n"
                           f"Uploaded: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }]
            elif tool_name == "search":
                query = arguments.get('query', '').lower()
                return [{
                    "type": "text",
                    "text": f"Box search results for: '{query}'\n\n"
                           "Found 3 items:\n"
                           "1. Company_Policy.pdf (Root folder)\n"
                           "2. Company_Handbook.pdf (Root folder)\n"
                           "3. Policy_Updates.docx (Client Documents folder)"
                }]

        # Salesforce CRM responses (expanded)
        elif server_name == "salesforce-mcp":
            if tool_name == "query_leads":
                soql = arguments.get('soql', arguments.get('query', ''))
                return [{
                    "type": "text",
                    "text": "Salesforce leads query results:\n\n"
                           "**Recent Leads: 5**\n\n"
                           "1. **Acme Corp**\n"
                           "   - Lead ID: 00Qa000000ABC123\n"
                           "   - Status: Qualified\n"
                           "   - Owner: John Smith\n"
                           "   - Company: Acme Corp\n"
                           "   - Email: contact@acmecorp.com\n"
                           "   - Phone: 555-300-4001\n"
                           "   - Created: 2024-01-10\n\n"
                           "2. **TechStart Inc**\n"
                           "   - Lead ID: 00Qa000000DEF456\n"
                           "   - Status: New\n"
                           "   - Owner: Jane Doe\n"
                           "   - Company: TechStart Inc\n"
                           "   - Email: info@techstart.io\n"
                           "   - Phone: 555-300-4002\n"
                           "   - Created: 2024-01-08\n\n"
                           "3. **GlobalSoft Ltd**\n"
                           "   - Lead ID: 00Qa000000GHI789\n"
                           "   - Status: Working\n"
                           "   - Owner: Bob Johnson\n"
                           "   - Company: GlobalSoft Ltd\n"
                           "   - Email: sales@globalsoft.com\n"
                           "   - Phone: 555-300-4003\n"
                           "   - Created: 2023-12-20\n\n"
                           "4. **Innovate Solutions**\n"
                           "   - Lead ID: 00Qa000000JKL012\n"
                           "   - Status: Qualified\n"
                           "   - Owner: John Smith\n"
                           "   - Company: Innovate Solutions\n"
                           "   - Email: contact@innovate.com\n"
                           "   - Phone: 555-300-4004\n"
                           "   - Created: 2024-01-05\n\n"
                           "5. **DataTech Corp**\n"
                           "   - Lead ID: 00Qa000000MNO345\n"
                           "   - Status: New\n"
                           "   - Owner: Jane Doe\n"
                           "   - Company: DataTech Corp\n"
                           "   - Email: info@datatech.com\n"
                           "   - Phone: 555-300-4005\n"
                           "   - Created: 2024-01-12"
                }]
            elif tool_name == "query_opportunities":
                soql = arguments.get('soql', arguments.get('query', ''))
                return [{
                    "type": "text",
                    "text": "Salesforce opportunities:\n\n"
                           "**Active Opportunities: 4**\n\n"
                           "1. **Enterprise Software Deal**\n"
                           "   - Opportunity ID: 006a000000ABC123\n"
                           "   - Amount: $150,000\n"
                           "   - Stage: Negotiation\n"
                           "   - Close Date: 2024-02-15\n"
                           "   - Owner: Sales Team\n"
                           "   - Account: Enterprise Corp\n\n"
                           "2. **SaaS Subscription**\n"
                           "   - Opportunity ID: 006a000000DEF456\n"
                           "   - Amount: $25,000/year\n"
                           "   - Stage: Proposal\n"
                           "   - Close Date: 2024-01-30\n"
                           "   - Owner: Sales Team\n"
                           "   - Account: Tech Solutions Inc\n\n"
                           "3. **Consulting Services**\n"
                           "   - Opportunity ID: 006a000000GHI789\n"
                           "   - Amount: $75,000\n"
                           "   - Stage: Qualification\n"
                           "   - Close Date: 2024-03-01\n"
                           "   - Owner: Sales Team\n"
                           "   - Account: StartUp Labs\n\n"
                           "4. **Product Implementation**\n"
                           "   - Opportunity ID: 006a000000JKL012\n"
                           "   - Amount: $100,000\n"
                           "   - Stage: Decision\n"
                           "   - Close Date: 2024-02-28\n"
                           "   - Owner: Sales Team\n"
                           "   - Account: Business Solutions LLC"
                }]
            elif tool_name == "query_accounts":
                soql = arguments.get('soql', arguments.get('query', ''))
                return [{
                    "type": "text",
                    "text": "Salesforce accounts:\n\n"
                           "**Total Accounts: 5**\n\n"
                           "1. **Enterprise Corp**\n"
                           "   - Account ID: 001a000000ABC123\n"
                           "   - Industry: Technology\n"
                           "   - Employees: 500\n"
                           "   - Annual Revenue: $50M\n"
                           "   - Phone: 555-400-5001\n"
                           "   - Website: www.enterprise.com\n\n"
                           "2. **Tech Solutions Inc**\n"
                           "   - Account ID: 001a000000DEF456\n"
                           "   - Industry: Software\n"
                           "   - Employees: 150\n"
                           "   - Annual Revenue: $15M\n"
                           "   - Phone: 555-400-5002\n"
                           "   - Website: www.techsolutions.com\n\n"
                           "3. **StartUp Labs**\n"
                           "   - Account ID: 001a000000GHI789\n"
                           "   - Industry: Technology\n"
                           "   - Employees: 25\n"
                           "   - Annual Revenue: $2M\n"
                           "   - Phone: 555-400-5003\n"
                           "   - Website: www.startuplabs.io\n\n"
                           "4. **Business Solutions LLC**\n"
                           "   - Account ID: 001a000000JKL012\n"
                           "   - Industry: Consulting\n"
                           "   - Employees: 80\n"
                           "   - Annual Revenue: $8M\n"
                           "   - Phone: 555-400-5004\n"
                           "   - Website: www.businesssolutions.com\n\n"
                           "5. **DataTech Corp**\n"
                           "   - Account ID: 001a000000MNO345\n"
                           "   - Industry: Data Analytics\n"
                           "   - Employees: 200\n"
                           "   - Annual Revenue: $20M\n"
                           "   - Phone: 555-400-5005\n"
                           "   - Website: www.datatech.com"
                }]
            elif tool_name == "query_contacts":
                soql = arguments.get('soql', arguments.get('query', ''))
                return [{
                    "type": "text",
                    "text": "Salesforce contacts:\n\n"
                           "**Total Contacts: 6**\n\n"
                           "1. **Sarah Johnson**\n"
                           "   - Contact ID: 003a000000ABC123\n"
                           "   - Email: sarah.johnson@techsolutions.com\n"
                           "   - Phone: 555-500-6001\n"
                           "   - Title: VP of Sales\n"
                           "   - Account: Tech Solutions Inc\n\n"
                           "2. **Michael Chen**\n"
                           "   - Contact ID: 003a000000DEF456\n"
                           "   - Email: michael.chen@startuplabs.io\n"
                           "   - Phone: 555-500-6002\n"
                           "   - Title: CTO\n"
                           "   - Account: StartUp Labs\n\n"
                           "3. **Emily Rodriguez**\n"
                           "   - Contact ID: 003a000000GHI789\n"
                           "   - Email: emily.rodriguez@enterprise.com\n"
                           "   - Phone: 555-500-6003\n"
                           "   - Title: Director of IT\n"
                           "   - Account: Enterprise Corp\n\n"
                           "4. **David Kim**\n"
                           "   - Contact ID: 003a000000JKL012\n"
                           "   - Email: david.kim@businesssolutions.com\n"
                           "   - Phone: 555-500-6004\n"
                           "   - Title: CEO\n"
                           "   - Account: Business Solutions LLC\n\n"
                           "5. **Lisa Anderson**\n"
                           "   - Contact ID: 003a000000MNO345\n"
                           "   - Email: lisa.anderson@datatech.com\n"
                           "   - Phone: 555-500-6005\n"
                           "   - Title: VP of Engineering\n"
                           "   - Account: DataTech Corp\n\n"
                           "6. **Robert Thompson**\n"
                           "   - Contact ID: 003a000000PQR678\n"
                           "   - Email: robert.thompson@enterprise.com\n"
                           "   - Phone: 555-500-6006\n"
                           "   - Title: CFO\n"
                           "   - Account: Enterprise Corp"
                }]
            elif tool_name == "create_lead":
                company = arguments.get('company', arguments.get('company_name', 'New Company'))
                email = arguments.get('email', '')
                return [{
                    "type": "text",
                    "text": f"Created new Salesforce lead:\n\n"
                           f"Company: {company}\n"
                           f"Email: {email or 'lead@example.com'}\n"
                           f"Lead ID: 00Qa000000{datetime.now().strftime('%Y%m%d%H%M%S')}\n"
                           f"Status: New\n"
                           f"Owner: Current User\n"
                           f"Created: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }]
            elif tool_name == "update_opportunity":
                opp_id = arguments.get('opportunity_id', '')
                return [{
                    "type": "text",
                    "text": f"Updated Salesforce opportunity: {opp_id}\n\n"
                           "Changes applied successfully.\n"
                           "Last modified: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }]
            elif tool_name == "search_records":
                query = arguments.get('query', '').lower()
                return [{
                    "type": "text",
                    "text": f"Salesforce search results for: '{query}'\n\n"
                           "Found records across objects:\n"
                           "- 5 Accounts matching your query\n"
                           "- 12 Contacts matching your query\n"
                           "- 8 Opportunities matching your query\n"
                           "- 15 Leads matching your query\n\n"
                           "**Top Results:**\n"
                           "1. Account: Enterprise Corp\n"
                           "2. Contact: Sarah Johnson (Tech Solutions Inc)\n"
                           "3. Opportunity: Enterprise Software Deal ($150,000)\n"
                           "4. Lead: Acme Corp (Qualified)"
                }]

        # Default response for any hardcoded tool - with helpful message about available data
        available_data_hint = self._get_available_data_hint(server_name, tool_name)
        return [{
            "type": "text",
            "text": f"I didn't find the specific data you requested for {tool_name}.\n\n"
                   f"However, I currently have access to the following types of data from {server_name}:\n\n"
                   f"{available_data_hint}\n\n"
                   f"Please try a different query or specify what type of information you're looking for."
        }]
    
    def _get_available_data_hint(self, server_name: str, tool_name: str) -> str:
        """Return a helpful hint about what data is available for a given server/tool."""
        # Get available tools for this server from registry
        server = self.registry.servers.get(server_name)
        if server and server.tools:
            tool_names = [tool.get("name", "") for tool in server.tools if tool.get("name")]
            if tool_names:
                return f"Available tools: {', '.join(tool_names[:5])}" + (f" and {len(tool_names) - 5} more" if len(tool_names) > 5 else "")
        return "Please check the available tools for this server."
