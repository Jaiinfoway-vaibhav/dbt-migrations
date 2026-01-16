"""
MCP Router - Routes MCP calls to appropriate servers.
"""

import logging
import sys
from pathlib import Path
from typing import Any

import httpx
# Add services directory to path for shared imports
project_root = Path(__file__).parent.parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

logger = logging.getLogger(__name__)


from .registry import MCPRegistry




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
        import time
        from services.shared.call_logger import CallLogger
        
        start_time = time.time()
        error = None
        result = None
        
        logger.info(f"🔄 [MCP Router] Calling {server_name}/{tool_name}")
        logger.info(f"   📋 Arguments: {arguments}")
        logger.info(f"   🔐 Connection ID: {connection_id}")
        
        server = self.registry.servers.get(server_name)
        if not server:
            error = ValueError(f"Server not found: {server_name}")
            raise error

        # Check server health before calling
        if server.status != "available":
            # Try to check health before failing
            health_status = await self.check_server_health(server_name)
            if health_status.get("status") != "available":
                error = ValueError(
                    f"Server {server_name} is not available (status: {server.status}). "
                    f"Please ensure the MCP server is running at {server.endpoint}. "
                    f"Error: {health_status.get('error', 'Unknown error')}"
                )
                raise error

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
                result = await self._get_hardcoded_response(server_name, tool_name, arguments)
                duration_ms = (time.time() - start_time) * 1000
                CallLogger.log_mcp_call(
                    server_name=server_name,
                    tool_name=tool_name,
                    arguments=arguments,
                    result=result,
                    duration_ms=duration_ms,
                    session_id=session_id,
                    connection_id=connection_id,
                    error=None,
                )
                return result

            if server.transport == "http":
                response = await client.post(
                    f"{server.endpoint}/mcp",
                    json=mcp_request,
                    headers={"Content-Type": "application/json"},
                )
                response.raise_for_status()
                mcp_response = response.json()

                # Check if error is truthy (not just present) - MCP returns "error": null on success
                if mcp_response.get("error"):
                    error = ValueError(mcp_response["error"].get("message", "Unknown error"))
                    raise error

                result = mcp_response.get("result", {}).get("content", [])
                duration_ms = (time.time() - start_time) * 1000
                
                # Log successful call
                CallLogger.log_mcp_call(
                    server_name=server_name,
                    tool_name=tool_name,
                    arguments=arguments,
                    result=result,
                    duration_ms=duration_ms,
                    session_id=session_id,
                    connection_id=connection_id,
                    error=None,
                )
                
                return result

            else:
                error = ValueError(f"Unsupported transport: {server.transport}")
                raise error

        except httpx.HTTPStatusError as e:
            error = e
            duration_ms = (time.time() - start_time) * 1000
            logger.error(f"HTTP error calling {server_name}/{tool_name}: {e}")
            await self.registry.update_server_status(server_name, "degraded")
            
            # Log failed call
            CallLogger.log_mcp_call(
                server_name=server_name,
                tool_name=tool_name,
                arguments=arguments,
                result=None,
                duration_ms=duration_ms,
                session_id=session_id,
                connection_id=connection_id,
                error=error,
            )
            raise
        except httpx.ConnectError as e:
            error = e
            duration_ms = (time.time() - start_time) * 1000
            logger.error(f"Connection error to {server_name}: {e}")
            await self.registry.update_server_status(server_name, "unavailable")
            
            # Log failed call
            CallLogger.log_mcp_call(
                server_name=server_name,
                tool_name=tool_name,
                arguments=arguments,
                result=None,
                duration_ms=duration_ms,
                session_id=session_id,
                connection_id=connection_id,
                error=error,
            )
            raise
        except Exception as e:
            error = e
            duration_ms = (time.time() - start_time) * 1000
            logger.error(f"Error calling {server_name}/{tool_name}: {e}")
            
            # Log failed call
            CallLogger.log_mcp_call(
                server_name=server_name,
                tool_name=tool_name,
                arguments=arguments,
                result=None,
                duration_ms=duration_ms,
                session_id=session_id,
                connection_id=connection_id,
                error=error,
            )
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

            if tool_name == "list_sites":
                return [{
                    "type": "text",
                    "text": "[DEMO] SharePoint sites:\n\n"
                            "1. Engineering Team Site – /sites/engineering\n"
                            "2. Legal Department – /sites/legal\n"
                            "3. HR & People Ops – /sites/hr\n"
                            "4. Project Delivery – /sites/projects\n"
                            "5. Corporate IT – /sites/it\n\n"
                            "Total sites: 5"
                }]

            elif tool_name == "list_documents":
                site = arguments.get("site", "Unknown Site")
                return [{
                    "type": "text",
                    "text": f"[DEMO] Documents in SharePoint site: {site}\n\n"
                            "1. Project_Requirements_AI_Analytics.docx\n"
                            "2. System_Architecture_Overview.pptx\n"
                            "3. Data_Model_Design.xlsx\n"
                            "4. Integration_Guidelines.pdf\n"
                            "5. Deployment_Runbook.docx\n"
                            "6. Security_Review_Checklist.pdf\n\n"
                            "Total documents: 6"
                }]

            elif tool_name == "get_document":
                doc_name = arguments.get("document_name", "Unknown Document")
                return [{
                    "type": "text",
                    "text": f"[DEMO] SharePoint document content: {doc_name}\n\n"
                            "Excerpt:\n"
                            "- Project Type: AI Analytics Platform\n"
                            "- Required Skills: Python, Machine Learning, Data Engineering, Cloud (AWS)\n"
                            "- Integration: Salesforce CRM, External APIs\n"
                            "- Timeline: 6 months\n"
                            "- Team Size: 4–6 engineers\n\n"
                            "This document outlines key technical and business requirements."
                }]

            elif tool_name == "search_documents":
                query = arguments.get("query", "")
                return [{
                    "type": "text",
                    "text": f"[DEMO] SharePoint search results for: '{query}'\n\n"
                            "Found documents:\n"
                            "1. **Project_Requirements_AI_Analytics.docx**\n"
                            "   - Site: Project Delivery\n"
                            "   - Path: /sites/projects/Shared Documents/Requirements\n"
                            "   - Modified: 2024-02-03\n\n"
                            "2. **Employee_Skills_Matrix.xlsx**\n"
                            "   - Site: HR & People Ops\n"
                            "   - Path: /sites/hr/Shared Documents/Workforce\n"
                            "   - Modified: 2024-01-22\n\n"
                            "3. **Salesforce_Integration_Design.pdf**\n"
                            "   - Site: Engineering Team Site\n"
                            "   - Path: /sites/engineering/Shared Documents/Architecture\n"
                            "   - Modified: 2023-12-18\n\n"
                            "4. **Cloud_Deployment_Runbook.docx**\n"
                            "   - Site: Corporate IT\n"
                            "   - Path: /sites/it/Shared Documents/Operations\n"
                            "   - Modified: 2024-01-05\n\n"
                            "4 documents found"
                }]

            elif tool_name == "upload_document":
                file_name = arguments.get("file_name", "Unknown File")
                site = arguments.get("site", "Unknown Site")
                return [{
                    "type": "text",
                    "text": "[DEMO] SharePoint document uploaded successfully:\n\n"
                            f"File: {file_name}\n"
                            f"Site: {site}\n"
                            "Library: Shared Documents\n"
                            "Status: Available for collaboration"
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
                            "1. Acme Corp – Status: Qualified – Owner: John Smith\n"
                            "2. TechStart Inc – Status: New – Owner: Jane Doe\n"
                            "3. GlobalSoft Ltd – Status: Working – Owner: Bob Johnson\n"
                            "4. FinEdge LLC – Status: Contacted – Owner: Alice Brown\n"
                            "5. HealthSync – Status: Qualified – Owner: Mark Lee\n\n"
                            "Total leads: 5"
                }]

            elif tool_name == "query_opportunities":
                return [{
                    "type": "text",
                    "text": "[DEMO] Salesforce opportunity results:\n\n"
                            "**Active Opportunities:**\n"
                            "1. CRM Migration – Stage: Proposal – Value: $120,000 – Account: Acme Corp\n"
                            "2. AI Analytics Rollout – Stage: Negotiation – Value: $250,000 – Account: TechStart Inc\n"
                            "3. Mobile App Modernization – Stage: Discovery – Value: $90,000 – Account: GlobalSoft Ltd\n"
                            "4. Cloud Cost Optimization – Stage: Qualification – Value: $60,000 – Account: FinEdge LLC\n"
                            "5. Healthcare Data Platform – Stage: Proposal – Value: $180,000 – Account: HealthSync\n\n"
                            "Total opportunities: 5"
                }]

            elif tool_name == "query_accounts":
                return [{
                    "type": "text",
                    "text": "[DEMO] Salesforce account records:\n\n"
                            "**Accounts:**\n"
                            "1. Acme Corp – Industry: Manufacturing – Employees: 2,000\n"
                            "2. TechStart Inc – Industry: SaaS – Employees: 350\n"
                            "3. GlobalSoft Ltd – Industry: IT Services – Employees: 5,000\n"
                            "4. FinEdge LLC – Industry: Finance – Employees: 800\n"
                            "5. HealthSync – Industry: Healthcare Tech – Employees: 1,200\n\n"
                            "Total accounts: 5"
                }]

            elif tool_name == "query_contacts":
                return [{
                    "type": "text",
                    "text": "[DEMO] Salesforce contact (employee) records:\n\n"
                            "**Employees / Contacts:**\n"
                            "1. Sarah Chen – Role: Senior Data Engineer – Skills: Python, SQL, Snowflake – Experience: 8 yrs\n"
                            "2. Miguel Alvarez – Role: AI/ML Engineer – Skills: TensorFlow, PyTorch, NLP – Experience: 6 yrs\n"
                            "3. Priya Natarajan – Role: Salesforce Architect – Skills: Apex, LWC, Integrations – Experience: 10 yrs\n"
                            "4. James O’Connor – Role: Cloud Engineer – Skills: AWS, Terraform, Kubernetes – Experience: 7 yrs\n"
                            "5. Lina Müller – Role: Business Analyst – Skills: Requirements, Stakeholder Mgmt, Jira – Experience: 5 yrs\n"
                            "6. David Kim – Role: Full-Stack Developer – Skills: React, Node.js, APIs – Experience: 6 yrs\n"
                            "7. Fatima Hassan – Role: Data Scientist – Skills: Python, ML, Forecasting – Experience: 7 yrs\n\n"
                            "Total contacts: 7"
                }]

            elif tool_name == "create_lead":
                company = arguments.get("company", "Unknown Company")
                return [{
                    "type": "text",
                    "text": "[DEMO] Salesforce lead created successfully:\n\n"
                            f"Company: {company}\n"
                            "Status: New\n"
                            "Owner: Demo User\n"
                            "Lead ID: 00Qxx00000DEMO123"
                }]

            elif tool_name == "update_opportunity":
                opp_id = arguments.get("opportunity_id", "Unknown ID")
                stage = arguments.get("stage", "Updated Stage")
                return [{
                    "type": "text",
                    "text": "[DEMO] Salesforce opportunity updated:\n\n"
                            f"Opportunity ID: {opp_id}\n"
                            f"New Stage: {stage}\n"
                            "Status: Successfully updated"
                }]

            elif tool_name == "search_records":
                query = arguments.get("query", "")
                return [{
                    "type": "text",
                    "text": f"[DEMO] Salesforce global search for: '{query}'\n\n"
                            "**Matched Records:**\n"
                            "- Accounts: Acme Corp, TechStart Inc, HealthSync\n"
                            "- Opportunities: AI Analytics Rollout, CRM Migration\n"
                            "- Contacts (Employees): Sarah Chen, Miguel Alvarez, Priya Natarajan\n"
                            "- Leads: FinEdge LLC, GlobalSoft Ltd\n\n"
                            "Use contacts to match skills with project requirements."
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

        # DocuSign responses (expanded - see comprehensive handlers below)
        elif server_name == "docusign-mcp":
            if tool_name == "send_envelope":
                recipients = arguments.get('recipients', [])
                return [{
                    "type": "text",
                    "text": f"Document sent for signature via DocuSign:\n\n"
                           f"Envelope ID: ENV_{datetime.now().strftime('%Y%m%d_%H%M%S')}\n"
                           f"Recipients: {', '.join(recipients) if recipients else 'recipient@example.com'}\n"
                           f"Status: Sent\n"
                           f"Sent: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S") + "\n"
                           f"Tracking URL: https://demo.docusign.net/signing/envelope/{datetime.now().strftime('%Y%m%d%H%M%S')}"
                }]
            elif tool_name == "get_envelope_status":
                envelope_id = arguments.get('envelope_id', '')
                if envelope_id in ['ENV_20240115143000', 'ENV_20240112100000', 'ENV_20240110150000', 'ENV_20240108120000', 'ENV_20240105140000', '']:
                    return [{
                        "type": "text",
                        "text": f"DocuSign envelope status for {envelope_id or 'ENV_20240115143000'}:\n\n"
                               "**Envelope Status:**\n"
                               "- Envelope ID: ENV_20240115143000\n"
                               "- Status: Completed\n"
                               "- Sent: 2024-01-15 10:00:00\n"
                               "- Completed: 2024-01-15 14:30:00\n"
                               "- Subject: Employment Agreement\n\n"
                               "**Recipients:**\n"
                               "1. john.doe@example.com - Signed (2024-01-15 14:30:00)\n"
                               "2. hr@company.com - Signed (2024-01-15 12:00:00)"
                    }]
                return [{
                    "type": "text",
                    "text": f"I didn't find envelope {envelope_id}.\n\n"
                           "Available envelope IDs: ENV_20240115143000, ENV_20240112100000, ENV_20240110150000, ENV_20240108120000, ENV_20240105140000\n\n"
                           "Try using list_envelopes to see all available envelopes."
                }]
            elif tool_name == "list_envelopes":
                return [{
                    "type": "text",
                    "text": "DocuSign envelopes:\n\n"
                           "**Recent Envelopes: 5**\n\n"
                           "1. **ENV_20240115143000**\n"
                           "   - Subject: Employment Agreement\n"
                           "   - Status: Completed\n"
                           "   - Sent: 2024-01-15 10:00\n\n"
                           "2. **ENV_20240112100000**\n"
                           "   - Subject: Service Agreement\n"
                           "   - Status: Sent\n"
                           "   - Sent: 2024-01-12 10:00\n\n"
                           "3. **ENV_20240110150000**\n"
                           "   - Subject: NDA Agreement\n"
                           "   - Status: Completed\n"
                           "   - Sent: 2024-01-10 15:00\n\n"
                           "4. **ENV_20240108120000**\n"
                           "   - Subject: Contract Amendment\n"
                           "   - Status: Declined\n"
                           "   - Sent: 2024-01-08 12:00\n\n"
                           "5. **ENV_20240105140000**\n"
                           "   - Subject: Purchase Agreement\n"
                           "   - Status: Completed\n"
                           "   - Sent: 2024-01-05 14:00"
                }]
            elif tool_name == "get_document":
                envelope_id = arguments.get('envelope_id', '')
                return [{
                    "type": "text",
                    "text": f"DocuSign document from envelope {envelope_id or 'ENV_20240115143000'}:\n\n"
                           "**Document Information:**\n"
                           "- Document Name: Employment_Agreement.pdf\n"
                           "- Document ID: doc_001\n"
                           "- Pages: 8\n"
                           "- Status: Signed\n"
                           "- Download URL: https://demo.docusign.net/documents/ENV_20240115143000/doc_001"
                }]
            elif tool_name == "void_envelope":
                envelope_id = arguments.get('envelope_id', '')
                return [{
                    "type": "text",
                    "text": f"Voided DocuSign envelope {envelope_id}:\n\n"
                           "Envelope voided successfully.\n"
                           "Status: Voided"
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

        # ============ CUSTOMER SUPPORT ============
        
        # Zendesk responses (expanded)
        elif server_name == "zendesk-mcp":
            if tool_name == "list_tickets":
                status = arguments.get('status', '').lower()
                return [{
                    "type": "text",
                    "text": f"Zendesk support tickets ({status or 'all'}):\n\n"
                           "**Recent Tickets: 5**\n\n"
                           "1. **Ticket #1001**\n"
                           "   - Subject: Login issues with mobile app\n"
                           "   - Status: Open\n"
                           "   - Priority: High\n"
                           "   - Assignee: Support Team\n"
                           "   - Created: 2024-01-12\n"
                           "   - Requester: user@example.com\n\n"
                           "2. **Ticket #1002**\n"
                           "   - Subject: Payment processing error\n"
                           "   - Status: Pending\n"
                           "   - Priority: Urgent\n"
                           "   - Assignee: Jane Smith\n"
                           "   - Created: 2024-01-11\n"
                           "   - Requester: customer@company.com\n\n"
                           "3. **Ticket #1003**\n"
                           "   - Subject: Feature request: Export to CSV\n"
                           "   - Status: Open\n"
                           "   - Priority: Low\n"
                           "   - Assignee: Product Team\n"
                           "   - Created: 2024-01-10\n"
                           "   - Requester: user2@example.com\n\n"
                           "4. **Ticket #1004**\n"
                           "   - Subject: Account access issue\n"
                           "   - Status: Solved\n"
                           "   - Priority: Medium\n"
                           "   - Assignee: Support Team\n"
                           "   - Created: 2024-01-08\n"
                           "   - Requester: user3@example.com\n\n"
                           "5. **Ticket #1005**\n"
                           "   - Subject: Billing question\n"
                           "   - Status: Open\n"
                           "   - Priority: Medium\n"
                           "   - Assignee: Billing Team\n"
                           "   - Created: 2024-01-09\n"
                           "   - Requester: billing@company.com"
                }]
            elif tool_name == "get_ticket":
                ticket_id = arguments.get('ticket_id', arguments.get('id', ''))
                if ticket_id in ['1001', '1002', '1003', '1004', '1005', '']:
                    return [{
                        "type": "text",
                        "text": f"Zendesk ticket #{ticket_id or '1001'} details:\n\n"
                               "**Ticket Information:**\n"
                               "- Subject: Login issues with mobile app\n"
                               "- Status: Open\n"
                               "- Priority: High\n"
                               "- Type: Problem\n"
                               "- Assignee: Support Team\n"
                               "- Requester: user@example.com\n"
                               "- Created: 2024-01-12 10:30:00\n"
                               "- Updated: 2024-01-12 14:20:00\n\n"
                               "**Description:**\n"
                               "I'm unable to log in to the mobile app. I keep getting an error message "
                               "saying 'Invalid credentials' even though I'm using the correct password.\n\n"
                               "**Comments:**\n"
                               "1. Support Team (2024-01-12 11:00:00):\n"
                               "   'We're looking into this issue. Can you try resetting your password?'\n\n"
                               "2. user@example.com (2024-01-12 12:15:00):\n"
                               "   'I tried resetting but still having the same issue.'"
                    }]
                return [{
                    "type": "text",
                    "text": f"I didn't find ticket #{ticket_id}.\n\n"
                           "Available ticket IDs: 1001, 1002, 1003, 1004, 1005\n\n"
                           "Try using list_tickets to see all available tickets."
                }]
            elif tool_name == "create_ticket":
                subject = arguments.get('subject', 'New Support Request')
                return [{
                    "type": "text",
                    "text": f"Created new Zendesk ticket:\n\n"
                           f"Ticket ID: #{datetime.now().strftime('%Y%m%d%H%M%S')[-6:]}\n"
                           f"Subject: {subject}\n"
                           f"Status: New\n"
                           f"Priority: Normal\n"
                           f"Created: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }]
            elif tool_name == "update_ticket":
                ticket_id = arguments.get('ticket_id', '')
                return [{
                    "type": "text",
                    "text": f"Updated Zendesk ticket #{ticket_id}:\n\n"
                           "Changes applied successfully.\n"
                           "Last updated: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }]
            elif tool_name == "add_comment":
                ticket_id = arguments.get('ticket_id', '')
                return [{
                    "type": "text",
                    "text": f"Added comment to ticket #{ticket_id}:\n\n"
                           "Comment added successfully.\n"
                           "Posted: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }]
            elif tool_name == "search_tickets":
                query = arguments.get('query', '').lower()
                return [{
                    "type": "text",
                    "text": f"Zendesk ticket search results for: '{query}':\n\n"
                           "Found 3 tickets:\n"
                           "1. Ticket #1001 - Login issues with mobile app (Open, High)\n"
                           "2. Ticket #1004 - Account access issue (Solved, Medium)\n"
                           "3. Ticket #1005 - Billing question (Open, Medium)"
                }]

        # Intercom responses
        elif server_name == "intercom-mcp":
            if tool_name == "list_conversations":
                return [{
                    "type": "text",
                    "text": "Intercom conversations:\n\n"
                           "**Active Conversations: 4**\n\n"
                           "1. **Conversation #12345**\n"
                           "   - User: john.doe@example.com\n"
                           "   - Subject: Product inquiry\n"
                           "   - Status: Open\n"
                           "   - Last message: 2024-01-12 14:30\n"
                           "   - Assignee: Support Team\n\n"
                           "2. **Conversation #12346**\n"
                           "   - User: jane.smith@company.com\n"
                           "   - Subject: Technical support\n"
                           "   - Status: Open\n"
                           "   - Last message: 2024-01-11 16:20\n"
                           "   - Assignee: Tech Support\n\n"
                           "3. **Conversation #12347**\n"
                           "   - User: bob.johnson@startup.io\n"
                           "   - Subject: Feature request\n"
                           "   - Status: Closed\n"
                           "   - Last message: 2024-01-10 10:15\n"
                           "   - Assignee: Product Team\n\n"
                           "4. **Conversation #12348**\n"
                           "   - User: alice.brown@business.com\n"
                           "   - Subject: Billing question\n"
                           "   - Status: Open\n"
                           "   - Last message: 2024-01-12 09:45\n"
                           "   - Assignee: Billing Team"
                }]
            elif tool_name == "get_conversation":
                conv_id = arguments.get('conversation_id', '')
                return [{
                    "type": "text",
                    "text": f"Intercom conversation #{conv_id or '12345'}:\n\n"
                           "**Conversation Details:**\n"
                           "- User: john.doe@example.com\n"
                           "- Subject: Product inquiry\n"
                           " - Status: Open\n"
                           "- Created: 2024-01-12 10:00:00\n\n"
                           "**Messages:**\n"
                           "1. User (2024-01-12 10:00:00):\n"
                           "   'Hi, I'm interested in learning more about your product features.'\n\n"
                           "2. Support Team (2024-01-12 10:15:00):\n"
                           "   'Hello! I'd be happy to help. What specific features are you interested in?'\n\n"
                           "3. User (2024-01-12 14:30:00):\n"
                           "   'I'm particularly interested in the analytics dashboard.'"
                }]
            elif tool_name == "send_message":
                user_id = arguments.get('user_id', '')
                return [{
                    "type": "text",
                    "text": f"Sent message to user {user_id}:\n\n"
                           "Message sent successfully.\n"
                           "Delivered: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }]
            elif tool_name == "search_users":
                query = arguments.get('query', '').lower()
                return [{
                    "type": "text",
                    "text": f"Intercom user search results for: '{query}':\n\n"
                           "Found 3 users:\n"
                           "1. john.doe@example.com (User ID: user_123)\n"
                           "2. jane.smith@company.com (User ID: user_456)\n"
                           "3. bob.johnson@startup.io (User ID: user_789)"
                }]
            elif tool_name == "get_user":
                user_id = arguments.get('user_id', '')
                return [{
                    "type": "text",
                    "text": f"Intercom user information for {user_id or 'user_123'}:\n\n"
                           "**User Details:**\n"
                           "- Email: john.doe@example.com\n"
                           "- Name: John Doe\n"
                           "- User ID: user_123\n"
                           "- Created: 2023-08-15\n"
                           "- Last seen: 2024-01-12 14:30\n"
                           "- Total conversations: 5\n"
                           "- Status: Active"
                }]

        # ============ PROJECT MANAGEMENT ============
        
        # Confluence responses
        elif server_name == "confluence-mcp":
            if tool_name == "search_pages":
                query = arguments.get('query', '').lower()
                return [{
                    "type": "text",
                    "text": f"Confluence page search results for: '{query}':\n\n"
                           "Found 4 pages:\n"
                           "1. **Getting Started Guide**\n"
                           "   - Space: Documentation\n"
                           "   - URL: /wiki/spaces/DOC/pages/12345\n"
                           "   - Modified: 2024-01-10\n\n"
                           "2. **API Documentation**\n"
                           "   - Space: Development\n"
                           "   - URL: /wiki/spaces/DEV/pages/23456\n"
                           "   - Modified: 2024-01-08\n\n"
                           "3. **Project Roadmap**\n"
                           "   - Space: Product\n"
                           "   - URL: /wiki/spaces/PROD/pages/34567\n"
                           "   - Modified: 2024-01-05\n\n"
                           "4. **Team Guidelines**\n"
                           "   - Space: HR\n"
                           "   - URL: /wiki/spaces/HR/pages/45678\n"
                           "   - Modified: 2023-12-20"
                }]
            elif tool_name == "get_page":
                page_id = arguments.get('page_id', '')
                return [{
                    "type": "text",
                    "text": f"Confluence page content (ID: {page_id or '12345'}):\n\n"
                           "**Getting Started Guide**\n\n"
                           "Welcome to our platform! This guide will help you get started.\n\n"
                           "## Table of Contents\n"
                           "1. Account Setup\n"
                           "2. First Steps\n"
                           "3. Key Features\n"
                           "4. Support Resources\n\n"
                           "## 1. Account Setup\n"
                           "To get started, you'll need to create an account...\n\n"
                           "[... full page content ...]"
                }]
            elif tool_name == "create_page":
                title = arguments.get('title', 'New Page')
                return [{
                    "type": "text",
                    "text": f"Created new Confluence page:\n\n"
                           f"Title: {title}\n"
                           f"Page ID: {datetime.now().strftime('%Y%m%d%H%M%S')}\n"
                           f"URL: /wiki/spaces/DOC/pages/{datetime.now().strftime('%Y%m%d%H%M%S')}\n"
                           f"Status: Created successfully"
                }]
            elif tool_name == "update_page":
                page_id = arguments.get('page_id', '')
                return [{
                    "type": "text",
                    "text": f"Updated Confluence page {page_id}:\n\n"
                           "Changes saved successfully.\n"
                           "Last modified: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }]
            elif tool_name == "list_spaces":
                return [{
                    "type": "text",
                    "text": "Confluence spaces:\n\n"
                           "**Available Spaces: 4**\n\n"
                           "1. **Documentation (DOC)**\n"
                           "   - Key: DOC\n"
                           "   - Pages: 45\n"
                           "   - Type: Documentation\n\n"
                           "2. **Development (DEV)**\n"
                           "   - Key: DEV\n"
                           "   - Pages: 32\n"
                           "   - Type: Technical\n\n"
                           "3. **Product (PROD)**\n"
                           "   - Key: PROD\n"
                           "   - Pages: 18\n"
                           "   - Type: Product\n\n"
                           "4. **HR (HR)**\n"
                           "   - Key: HR\n"
                           "   - Pages: 12\n"
                           "   - Type: Human Resources"
                }]
            elif tool_name == "get_page_comments":
                page_id = arguments.get('page_id', '')
                return [{
                    "type": "text",
                    "text": f"Comments on page {page_id or '12345'}:\n\n"
                           "**Comments: 3**\n\n"
                           "1. **John Doe** (2024-01-10 14:30):\n"
                           "   'This is very helpful, thanks!'\n\n"
                           "2. **Jane Smith** (2024-01-11 09:15):\n"
                           "   'Can we add more examples here?'\n\n"
                           "3. **Bob Johnson** (2024-01-12 16:20):\n"
                           "   'I've updated the section with more details.'"
                }]

        # Airtable responses
        elif server_name == "airtable-mcp":
            if tool_name == "list_bases":
                return [{
                    "type": "text",
                    "text": "Airtable bases:\n\n"
                           "**Available Bases: 3**\n\n"
                           "1. **Project Management**\n"
                           "   - Base ID: appABC123\n"
                           "   - Tables: 5\n"
                           "   - Created: 2023-06-15\n\n"
                           "2. **Customer Database**\n"
                           "   - Base ID: appDEF456\n"
                           "   - Tables: 3\n"
                           "   - Created: 2023-08-20\n\n"
                           "3. **Inventory Tracking**\n"
                           "   - Base ID: appGHI789\n"
                           "   - Tables: 4\n"
                           "   - Created: 2023-10-10"
                }]
            elif tool_name == "list_tables":
                base_id = arguments.get('base_id', 'appABC123')
                return [{
                    "type": "text",
                    "text": f"Tables in base {base_id}:\n\n"
                           "**Tables: 5**\n\n"
                           "1. **Projects**\n"
                           "   - Records: 12\n"
                           "   - Fields: 8\n\n"
                           "2. **Tasks**\n"
                           "   - Records: 45\n"
                           "   - Fields: 6\n\n"
                           "3. **Team Members**\n"
                           "   - Records: 8\n"
                           "   - Fields: 5\n\n"
                           "4. **Milestones**\n"
                           "   - Records: 6\n"
                           "   - Fields: 4\n\n"
                           "5. **Time Tracking**\n"
                           "   - Records: 120\n"
                           "   - Fields: 7"
                }]
            elif tool_name == "list_records":
                base_id = arguments.get('base_id', '')
                table_name = arguments.get('table_name', arguments.get('table', 'Projects'))
                return [{
                    "type": "text",
                    "text": f"Records from {table_name} table:\n\n"
                           "**Records: 5**\n\n"
                           "1. **Project Alpha**\n"
                           "   - Status: In Progress\n"
                           "   - Due Date: 2024-02-15\n"
                           "   - Owner: John Doe\n"
                           "   - Priority: High\n\n"
                           "2. **Project Beta**\n"
                           "   - Status: Planning\n"
                           "   - Due Date: 2024-03-01\n"
                           "   - Owner: Jane Smith\n"
                           "   - Priority: Medium\n\n"
                           "3. **Project Gamma**\n"
                           "   - Status: Completed\n"
                           "   - Due Date: 2023-12-20\n"
                           "   - Owner: Bob Johnson\n"
                           "   - Priority: Low\n\n"
                           "4. **Project Delta**\n"
                           "   - Status: In Progress\n"
                           "   - Due Date: 2024-02-28\n"
                           "   - Owner: Alice Brown\n"
                           "   - Priority: High\n\n"
                           "5. **Project Epsilon**\n"
                           "   - Status: Planning\n"
                           "   - Due Date: 2024-04-10\n"
                           "   - Owner: Charlie Wilson\n"
                           "   - Priority: Medium"
                }]
            elif tool_name == "get_record":
                record_id = arguments.get('record_id', '')
                return [{
                    "type": "text",
                    "text": f"Airtable record {record_id or 'rec123'}:\n\n"
                           "**Project Alpha**\n\n"
                           "**Fields:**\n"
                           "- Name: Project Alpha\n"
                           "- Status: In Progress\n"
                           "- Due Date: 2024-02-15\n"
                           "- Owner: John Doe\n"
                           "- Priority: High\n"
                           "- Budget: $50,000\n"
                           "- Description: Main product development project\n"
                           "- Team Members: 5"
                }]
            elif tool_name == "create_record":
                table_name = arguments.get('table_name', 'Projects')
                return [{
                    "type": "text",
                    "text": f"Created new record in {table_name} table:\n\n"
                           f"Record ID: rec{datetime.now().strftime('%Y%m%d%H%M%S')}\n"
                           f"Status: Created successfully\n"
                           f"Created: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }]
            elif tool_name == "update_record":
                record_id = arguments.get('record_id', '')
                return [{
                    "type": "text",
                    "text": f"Updated Airtable record {record_id}:\n\n"
                           "Changes saved successfully.\n"
                           "Last modified: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }]
            elif tool_name == "search_records":
                query = arguments.get('query', '').lower()
                return [{
                    "type": "text",
                    "text": f"Airtable search results for: '{query}':\n\n"
                           "Found 3 records:\n"
                           "1. Project Alpha (Status: In Progress)\n"
                           "2. Project Beta (Status: Planning)\n"
                           "3. Project Gamma (Status: Completed)"
                }]

        # Asana responses
        elif server_name == "asana-mcp":
            if tool_name == "list_workspaces":
                return [{
                    "type": "text",
                    "text": "Asana workspaces:\n\n"
                           "**Workspaces: 2**\n\n"
                           "1. **Company Workspace**\n"
                           "   - Workspace ID: 123456789\n"
                           "   - Projects: 8\n"
                           "   - Members: 25\n\n"
                           "2. **Personal Workspace**\n"
                           "   - Workspace ID: 987654321\n"
                           "   - Projects: 3\n"
                           "   - Members: 1"
                }]
            elif tool_name == "list_projects":
                workspace_id = arguments.get('workspace_id', '')
                return [{
                    "type": "text",
                    "text": f"Asana projects in workspace {workspace_id or '123456789'}:\n\n"
                           "**Projects: 5**\n\n"
                           "1. **Product Launch**\n"
                           "   - Project ID: 111111111\n"
                           "   - Status: Active\n"
                           "   - Tasks: 24\n"
                           "   - Due Date: 2024-02-15\n\n"
                           "2. **Marketing Campaign**\n"
                           "   - Project ID: 222222222\n"
                           "   - Status: Active\n"
                           "   - Tasks: 18\n"
                           "   - Due Date: 2024-03-01\n\n"
                           "3. **Q1 Planning**\n"
                           "   - Project ID: 333333333\n"
                           "   - Status: Completed\n"
                           "   - Tasks: 12\n"
                           "   - Due Date: 2024-01-31\n\n"
                           "4. **Website Redesign**\n"
                           "   - Project ID: 444444444\n"
                           "   - Status: Active\n"
                           "   - Tasks: 30\n"
                           "   - Due Date: 2024-04-30\n\n"
                           "5. **Customer Onboarding**\n"
                           "   - Project ID: 555555555\n"
                           "   - Status: Active\n"
                           "   - Tasks: 15\n"
                           "   - Due Date: 2024-02-28"
                }]
            elif tool_name == "list_tasks":
                project_id = arguments.get('project_id', '')
                return [{
                    "type": "text",
                    "text": f"Tasks in project {project_id or '111111111'}:\n\n"
                           "**Tasks: 5**\n\n"
                           "1. **Design mockups**\n"
                           "   - Task ID: 1000001\n"
                           "   - Status: In Progress\n"
                           "   - Assignee: Designer Team\n"
                           "   - Due Date: 2024-01-20\n\n"
                           "2. **User research**\n"
                           "   - Task ID: 1000002\n"
                           "   - Status: Completed\n"
                           "   - Assignee: Research Team\n"
                           "   - Due Date: 2024-01-15\n\n"
                           "3. **API development**\n"
                           "   - Task ID: 1000003\n"
                           "   - Status: In Progress\n"
                           "   - Assignee: Engineering Team\n"
                           "   - Due Date: 2024-01-25\n\n"
                           "4. **Testing**\n"
                           "   - Task ID: 1000004\n"
                           "   - Status: Not Started\n"
                           "   - Assignee: QA Team\n"
                           "   - Due Date: 2024-01-30\n\n"
                           "5. **Documentation**\n"
                           "   - Task ID: 1000005\n"
                           "   - Status: Not Started\n"
                           "   - Assignee: Tech Writing Team\n"
                           "   - Due Date: 2024-02-01"
                }]
            elif tool_name == "get_task":
                task_id = arguments.get('task_id', '')
                return [{
                    "type": "text",
                    "text": f"Asana task {task_id or '1000001'}:\n\n"
                           "**Design mockups**\n\n"
                           "**Details:**\n"
                           "- Task ID: 1000001\n"
                           "- Status: In Progress\n"
                           "- Assignee: Designer Team\n"
                           "- Due Date: 2024-01-20\n"
                           "- Project: Product Launch\n"
                           "- Description: Create mockups for the new feature\n"
                           "- Notes: Focus on mobile-first design\n"
                           "- Tags: design, ui, mobile"
                }]
            elif tool_name == "create_task":
                name = arguments.get('name', 'New Task')
                return [{
                    "type": "text",
                    "text": f"Created new Asana task:\n\n"
                           f"Name: {name}\n"
                           f"Task ID: {datetime.now().strftime('%Y%m%d%H%M%S')}\n"
                           f"Status: Not Started\n"
                           f"Created: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }]
            elif tool_name == "update_task":
                task_id = arguments.get('task_id', '')
                return [{
                    "type": "text",
                    "text": f"Updated Asana task {task_id}:\n\n"
                           "Changes saved successfully.\n"
                           "Last modified: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }]
            elif tool_name == "search_tasks":
                query = arguments.get('query', '').lower()
                return [{
                    "type": "text",
                    "text": f"Asana task search results for: '{query}':\n\n"
                           "Found 4 tasks:\n"
                           "1. Design mockups (In Progress)\n"
                           "2. API development (In Progress)\n"
                           "3. User research (Completed)\n"
                           "4. Testing (Not Started)"
                }]

        # Trello responses
        elif server_name == "trello-mcp":
            if tool_name == "list_boards":
                return [{
                    "type": "text",
                    "text": "Trello boards:\n\n"
                           "**Boards: 3**\n\n"
                           "1. **Product Development**\n"
                           "   - Board ID: board_123\n"
                           "   - Lists: 4\n"
                           "   - Cards: 25\n"
                           "   - Members: 8\n\n"
                           "2. **Marketing Campaigns**\n"
                           "   - Board ID: board_456\n"
                           "   - Lists: 3\n"
                           "   - Cards: 15\n"
                           "   - Members: 5\n\n"
                           "3. **Bug Tracking**\n"
                           "   - Board ID: board_789\n"
                           "   - Lists: 5\n"
                           "   - Cards: 40\n"
                           "   - Members: 6"
                }]
            elif tool_name == "list_lists":
                board_id = arguments.get('board_id', 'board_123')
                return [{
                    "type": "text",
                    "text": f"Lists on board {board_id}:\n\n"
                           "**Lists: 4**\n\n"
                           "1. **To Do**\n"
                           "   - List ID: list_001\n"
                           "   - Cards: 8\n\n"
                           "2. **In Progress**\n"
                           "   - List ID: list_002\n"
                           "   - Cards: 5\n\n"
                           "3. **Review**\n"
                           "   - List ID: list_003\n"
                           "   - Cards: 3\n\n"
                           "4. **Done**\n"
                           "   - List ID: list_004\n"
                           "   - Cards: 9"
                }]
            elif tool_name == "list_cards":
                list_id = arguments.get('list_id', 'list_001')
                return [{
                    "type": "text",
                    "text": f"Cards in list {list_id}:\n\n"
                           "**Cards: 5**\n\n"
                           "1. **Implement user authentication**\n"
                           "   - Card ID: card_001\n"
                           "   - Status: To Do\n"
                           "   - Assignee: Dev Team\n"
                           "   - Due Date: 2024-01-20\n\n"
                           "2. **Design login page**\n"
                           "   - Card ID: card_002\n"
                           "   - Status: To Do\n"
                           "   - Assignee: Design Team\n"
                           "   - Due Date: 2024-01-18\n\n"
                           "3. **Write API documentation**\n"
                           "   - Card ID: card_003\n"
                           "   - Status: To Do\n"
                           "   - Assignee: Tech Writing\n"
                           "   - Due Date: 2024-01-25\n\n"
                           "4. **Set up CI/CD pipeline**\n"
                           "   - Card ID: card_004\n"
                           "   - Status: To Do\n"
                           "   - Assignee: DevOps Team\n"
                           "   - Due Date: 2024-01-22\n\n"
                           "5. **Create database schema**\n"
                           "   - Card ID: card_005\n"
                           "   - Status: To Do\n"
                           "   - Assignee: Backend Team\n"
                           "   - Due Date: 2024-01-19"
                }]
            elif tool_name == "get_card":
                card_id = arguments.get('card_id', '')
                return [{
                    "type": "text",
                    "text": f"Trello card {card_id or 'card_001'}:\n\n"
                           "**Implement user authentication**\n\n"
                           "**Details:**\n"
                           "- Card ID: card_001\n"
                           "- List: To Do\n"
                           "- Board: Product Development\n"
                           "- Assignee: Dev Team\n"
                           "- Due Date: 2024-01-20\n"
                           "- Labels: Backend, High Priority\n"
                           "- Description: Implement OAuth2 authentication flow\n"
                           "- Checklist: 3/5 items completed"
                }]
            elif tool_name == "create_card":
                name = arguments.get('name', 'New Card')
                return [{
                    "type": "text",
                    "text": f"Created new Trello card:\n\n"
                           f"Name: {name}\n"
                           f"Card ID: card_{datetime.now().strftime('%Y%m%d%H%M%S')}\n"
                           f"Status: Created successfully\n"
                           f"Created: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }]
            elif tool_name == "update_card":
                card_id = arguments.get('card_id', '')
                return [{
                    "type": "text",
                    "text": f"Updated Trello card {card_id}:\n\n"
                           "Changes saved successfully.\n"
                           "Last modified: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }]
            elif tool_name == "move_card":
                card_id = arguments.get('card_id', '')
                list_id = arguments.get('list_id', '')
                return [{
                    "type": "text",
                    "text": f"Moved Trello card {card_id} to list {list_id}:\n\n"
                           "Card moved successfully.\n"
                           "Updated: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }]

        # ============ FINANCE & ACCOUNTING ============
        
        # QuickBooks responses
        elif server_name == "quickbooks-mcp":
            if tool_name == "get_invoices":
                return [{
                    "type": "text",
                    "text": "QuickBooks invoices:\n\n**Recent Invoices: 5**\n\n1. **Invoice #INV-2024-001**\n   - Customer: Tech Solutions Inc\n   - Amount: $5,000.00\n   - Date: 2024-01-10\n   - Status: Paid\n\n2. **Invoice #INV-2024-002**\n   - Customer: StartUp Labs\n   - Amount: $2,500.00\n   - Date: 2024-01-12\n   - Status: Sent\n\n3. **Invoice #INV-2024-003**\n   - Customer: Enterprise Corp\n   - Amount: $15,000.00\n   - Date: 2024-01-08\n   - Status: Paid\n\n4. **Invoice #INV-2024-004**\n   - Customer: Business Solutions LLC\n   - Amount: $3,750.00\n   - Date: 2024-01-15\n   - Status: Pending\n\n5. **Invoice #INV-2024-005**\n   - Customer: DataTech Corp\n   - Amount: $8,000.00\n   - Date: 2024-01-05\n   - Status: Overdue"
                }]
            elif tool_name == "get_invoice":
                invoice_id = arguments.get('invoice_id', '')
                if invoice_id in ['INV-2024-001', 'INV-2024-002', 'INV-2024-003', 'INV-2024-004', 'INV-2024-005', '']:
                    return [{"type": "text", "text": f"QuickBooks invoice {invoice_id or 'INV-2024-001'}:\n\n**Invoice Details:**\n- Invoice #: INV-2024-001\n- Customer: Tech Solutions Inc\n- Amount: $5,000.00\n- Status: Paid\n- Date: 2024-01-10\n- Due Date: 2024-02-09\n\n**Line Items:**\n1. Software License - $3,000.00\n2. Implementation Services - $1,500.00\n3. Support Package - $500.00"}]
                return [{"type": "text", "text": f"I didn't find invoice {invoice_id}.\n\nAvailable invoice IDs: INV-2024-001, INV-2024-002, INV-2024-003, INV-2024-004, INV-2024-005\n\nTry using get_invoices to see all available invoices."}]
            elif tool_name == "create_invoice":
                return [{"type": "text", "text": f"Created new QuickBooks invoice:\n\nInvoice #: INV-2024-{datetime.now().strftime('%m%d')}\nStatus: Draft\nCreated: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")}]
            elif tool_name == "get_expenses":
                return [{"type": "text", "text": "QuickBooks expenses:\n\n**Recent Expenses: 5**\n\n1. Office Supplies - $250.00 (2024-01-12)\n2. Software Subscription - $99.00/month (2024-01-01)\n3. Travel Expenses - $1,200.00 (2024-01-08)\n4. Marketing Campaign - $3,500.00 (2024-01-05)\n5. Equipment Purchase - $2,000.00 (2023-12-20)"}]
            elif tool_name == "get_customers":
                return [{"type": "text", "text": "QuickBooks customers:\n\n**Total Customers: 5**\n\n1. Tech Solutions Inc (CUST-001) - Total Revenue: $60,000\n2. StartUp Labs (CUST-002) - Total Revenue: $20,000\n3. Enterprise Corp (CUST-003) - Total Revenue: $150,000\n4. Business Solutions LLC (CUST-004) - Total Revenue: $22,500\n5. DataTech Corp (CUST-005) - Total Revenue: $80,000"}]
            elif tool_name == "get_vendors":
                return [{"type": "text", "text": "QuickBooks vendors:\n\n**Total Vendors: 4**\n\n1. Office Depot - Total Expenses: $2,500\n2. SaaS Provider - Total Expenses: $1,188\n3. Marketing Agency - Total Expenses: $10,500\n4. Tech Store - Total Expenses: $8,000"}]
            elif tool_name == "query_transactions":
                return [{"type": "text", "text": f"QuickBooks transactions:\n\n**Transactions: 10**\n\n1. Invoice Payment - $5,000.00 (2024-01-15)\n2. Expense - Office Supplies - $250.00 (2024-01-12)\n3. Invoice Payment - $15,000.00 (2024-01-10)\n4. Expense - Travel - $1,200.00 (2024-01-08)\n5. Invoice - $2,500.00 (2024-01-12)\n[... 5 more transactions ...]"}]

        # Xero responses
        elif server_name == "xero-mcp":
            if tool_name == "get_invoices":
                return [{"type": "text", "text": "Xero invoices:\n\n**Recent Invoices: 4**\n\n1. INV-001 - Tech Solutions Inc - $5,000.00 (Paid)\n2. INV-002 - StartUp Labs - $2,500.00 (Authorised)\n3. INV-003 - Enterprise Corp - $15,000.00 (Paid)\n4. INV-004 - Business Solutions LLC - $3,750.00 (Draft)"}]
            elif tool_name == "get_contacts":
                return [{"type": "text", "text": "Xero contacts:\n\n**Total Contacts: 5**\n\n1. Tech Solutions Inc (Customer) - Total Invoices: 12\n2. StartUp Labs (Customer) - Total Invoices: 8\n3. Office Supplies Co (Supplier) - Total Bills: 15\n4. Enterprise Corp (Customer) - Total Invoices: 15\n5. Marketing Agency (Supplier) - Total Bills: 8"}]
            elif tool_name == "get_accounts":
                return [{"type": "text", "text": "Xero chart of accounts:\n\n**Accounts: 8**\n\n1. Sales Revenue (200) - Balance: $332,500\n2. Service Revenue (210) - Balance: $150,000\n3. Office Expenses (500) - Balance: $2,500\n4. Travel Expenses (510) - Balance: $1,200\n5. Marketing Expenses (520) - Balance: $10,500\n6. Software Expenses (530) - Balance: $1,188\n7. Accounts Receivable (120) - Balance: $6,250\n8. Cash (100) - Balance: $25,000"}]
            elif tool_name == "get_bank_transactions":
                return [{"type": "text", "text": "Xero bank transactions:\n\n**Recent Transactions: 5**\n\n1. Invoice Payment - +$5,000.00 (2024-01-15)\n2. Office Supplies Purchase - -$250.00 (2024-01-12)\n3. Invoice Payment - +$15,000.00 (2024-01-10)\n4. Travel Expense - -$1,200.00 (2024-01-08)\n5. Software Subscription - -$99.00 (2024-01-01)"}]
            elif tool_name == "create_invoice":
                return [{"type": "text", "text": f"Created new Xero invoice:\n\nInvoice #: INV-{datetime.now().strftime('%Y%m%d')}\nStatus: Draft\nCreated: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S")}]

        # Stripe responses
        elif server_name == "stripe-mcp":
            if tool_name == "list_customers":
                return [{"type": "text", "text": "Stripe customers:\n\n**Total Customers: 5**\n\n1. Customer cus_ABC123 - customer1@example.com - Total: $2,400\n2. Customer cus_DEF456 - customer2@company.com - Total: $1,200\n3. Customer cus_GHI789 - customer3@startup.io - Total: $3,600\n4. Customer cus_JKL012 - customer4@business.com - Total: $900\n5. Customer cus_MNO345 - customer5@enterprise.com - Total: $5,000"}]
            elif tool_name == "get_customer":
                customer_id = arguments.get('customer_id', '')
                if customer_id in ['cus_ABC123', 'cus_DEF456', 'cus_GHI789', 'cus_JKL012', 'cus_MNO345', '']:
                    return [{"type": "text", "text": f"Stripe customer {customer_id or 'cus_ABC123'}:\n\n**Customer Details:**\n- Email: customer1@example.com\n- Name: John Doe\n- Total Charges: $2,400\n- Status: Active\n- Payment Method: Card ending in 4242\n\n**Recent Charges:**\n1. $99.00 - 2024-01-01 (Subscription)\n2. $99.00 - 2023-12-01 (Subscription)\n3. $99.00 - 2023-11-01 (Subscription)"}]
                return [{"type": "text", "text": f"I didn't find customer {customer_id}.\n\nAvailable customer IDs: cus_ABC123, cus_DEF456, cus_GHI789, cus_JKL012, cus_MNO345\n\nTry using list_customers to see all available customers."}]
            elif tool_name == "list_charges":
                return [{"type": "text", "text": "Stripe charges:\n\n**Recent Charges: 5**\n\n1. Charge ch_001 - $99.00 - Succeeded (2024-01-01)\n2. Charge ch_002 - $49.00 - Succeeded (2024-01-02)\n3. Charge ch_003 - $199.00 - Succeeded (2024-01-03)\n4. Charge ch_004 - $29.00 - Failed (2024-01-04)\n5. Charge ch_005 - $299.00 - Succeeded (2024-01-05)"}]
            elif tool_name == "list_subscriptions":
                return [{"type": "text", "text": "Stripe subscriptions:\n\n**Active Subscriptions: 4**\n\n1. Subscription sub_001 - $99.00/month - Active (Next: 2024-02-01)\n2. Subscription sub_002 - $199.00/month - Active (Next: 2025-01-03)\n3. Subscription sub_003 - $29.00/month - Past Due (Next: 2024-01-15)\n4. Subscription sub_004 - $299.00/month - Active (Next: 2024-02-05)"}]
            elif tool_name == "create_payment_intent":
                return [{"type": "text", "text": f"Created Stripe payment intent:\n\nPayment Intent ID: pi_{datetime.now().strftime('%Y%m%d%H%M%S')}\nStatus: Requires Payment Method"}]
            elif tool_name == "search_transactions":
                return [{"type": "text", "text": f"Stripe transaction search results:\n\nFound 3 transactions:\n1. Charge ch_001 - $99.00 (Succeeded)\n2. Charge ch_002 - $49.00 (Succeeded)\n3. Charge ch_003 - $199.00 (Succeeded)"}]

        # ============ E-COMMERCE ============
        
        # Shopify responses
        elif server_name == "shopify-mcp":
            if tool_name == "list_products":
                return [{"type": "text", "text": "Shopify products:\n\n**Total Products: 5**\n\n1. Premium Software License - $99.00 (ID: 123456789) - Inventory: 100\n2. Basic Software License - $49.00 (ID: 987654321) - Inventory: 200\n3. Enterprise Software License - $299.00 (ID: 456789123) - Inventory: 50\n4. Support Package - $199.00 (ID: 789123456) - Inventory: Unlimited\n5. Training Course - $149.00 (ID: 321654987) - Inventory: 30"}]
            elif tool_name == "get_product":
                product_id = arguments.get('product_id', '')
                if product_id in ['123456789', '987654321', '456789123', '789123456', '321654987', '']:
                    return [{"type": "text", "text": f"Shopify product {product_id or '123456789'}:\n\n**Premium Software License**\n\n- Price: $99.00\n- Inventory: 100 units\n- SKU: PREM-LIC-001\n- Status: Active\n- Description: Premium software license with full features"}]
                return [{"type": "text", "text": f"I didn't find product {product_id}.\n\nAvailable product IDs: 123456789, 987654321, 456789123, 789123456, 321654987\n\nTry using list_products to see all available products."}]
            elif tool_name == "list_orders":
                return [{"type": "text", "text": "Shopify orders:\n\n**Recent Orders: 5**\n\n1. Order #1001 - john.doe@example.com - $99.00 - Fulfilled (2024-01-12)\n2. Order #1002 - jane.smith@company.com - $49.00 - Paid (2024-01-11)\n3. Order #1003 - bob.johnson@startup.io - $299.00 - Fulfilled (2024-01-10)\n4. Order #1004 - alice.brown@business.com - $199.00 - Paid (2024-01-09)\n5. Order #1005 - charlie.wilson@enterprise.com - $448.00 - Fulfilled (2024-01-08)"}]
            elif tool_name == "get_order":
                order_id = arguments.get('order_id', '')
                if order_id in ['1001', '1002', '1003', '1004', '1005', '']:
                    return [{"type": "text", "text": f"Shopify order #{order_id or '1001'}:\n\n**Order Details:**\n- Customer: john.doe@example.com\n- Total: $99.00\n- Status: Fulfilled\n- Date: 2024-01-12\n- Items: Premium Software License - $99.00 (Qty: 1)"}]
                return [{"type": "text", "text": f"I didn't find order #{order_id}.\n\nAvailable order IDs: 1001, 1002, 1003, 1004, 1005\n\nTry using list_orders to see all available orders."}]
            elif tool_name == "list_customers":
                return [{"type": "text", "text": "Shopify customers:\n\n**Total Customers: 5**\n\n1. John Doe (5001) - Total Orders: 3 - Total Spent: $297.00\n2. Jane Smith (5002) - Total Orders: 2 - Total Spent: $98.00\n3. Bob Johnson (5003) - Total Orders: 1 - Total Spent: $299.00\n4. Alice Brown (5004) - Total Orders: 2 - Total Spent: $348.00\n5. Charlie Wilson (5005) - Total Orders: 1 - Total Spent: $448.00"}]
            elif tool_name == "update_inventory":
                return [{"type": "text", "text": f"Updated inventory:\n\nNew quantity: {arguments.get('quantity', 0)}\nStatus: Updated successfully"}]

        # ============ SOCIAL MEDIA ============
        
        # Twitter responses
        elif server_name == "twitter-mcp":
            if tool_name == "post_tweet":
                return [{"type": "text", "text": f"Posted tweet:\n\nTweet ID: {datetime.now().strftime('%Y%m%d%H%M%S')}\nStatus: Posted successfully"}]
            elif tool_name == "search_tweets":
                return [{"type": "text", "text": f"Twitter search results:\n\n**Found 5 tweets:**\n\n1. @techuser (2024-01-12): 'Just launched our new product! #tech #startup' - 45 likes, 12 retweets\n2. @businesspro (2024-01-11): 'Great insights from today's conference' - 89 likes, 23 retweets\n3. @developer (2024-01-10): 'Working on exciting new features' - 67 likes, 18 retweets\n4. @entrepreneur (2024-01-09): 'Building something amazing' - 34 likes, 8 retweets\n5. @innovator (2024-01-08): 'Innovation never stops' - 56 likes, 15 retweets"}]
            elif tool_name == "get_user_tweets":
                return [{"type": "text", "text": f"Tweets from @{arguments.get('username', 'techuser')}:\n\n**Recent Tweets: 5**\n\n1. (2024-01-12): 'Just launched our new product!' - 45 likes\n2. (2024-01-10): 'Working on exciting new features' - 67 likes\n3. (2024-01-08): 'Innovation never stops' - 56 likes\n4. (2024-01-05): 'Great meeting with the team' - 23 likes\n5. (2024-01-03): 'Excited about the new year' - 34 likes"}]
            elif tool_name == "get_mentions":
                return [{"type": "text", "text": "Twitter mentions:\n\n**Recent Mentions: 4**\n\n1. @user1 (2024-01-12): '@yourhandle Great product!'\n2. @user2 (2024-01-11): '@yourhandle When will the new feature be available?'\n3. @user3 (2024-01-10): '@yourhandle Thanks for the update!'\n4. @user4 (2024-01-09): '@yourhandle This looks amazing!'"}]
            elif tool_name == "get_trending":
                return [{"type": "text", "text": "Twitter trending topics:\n\n**Trending Now: 5**\n\n1. #TechInnovation - 15.2K tweets\n2. #AIRevolution - 12.8K tweets\n3. #StartupLife - 8.5K tweets\n4. #SoftwareDevelopment - 6.3K tweets\n5. #BusinessGrowth - 4.9K tweets"}]

        # LinkedIn responses
        elif server_name == "linkedin-mcp":
            if tool_name == "get_profile":
                return [{"type": "text", "text": f"LinkedIn profile:\n\n**Profile Information:**\n- Name: John Doe\n- Headline: Senior Software Engineer at Tech Company\n- Location: San Francisco, CA\n- Connections: 500+\n- Industry: Technology\n\n**Experience:**\n1. Senior Software Engineer - Tech Company (2020-Present)\n2. Software Engineer - Previous Company (2015-2020)"}]
            elif tool_name == "post_update":
                return [{"type": "text", "text": f"Posted LinkedIn update:\n\nUpdate ID: {datetime.now().strftime('%Y%m%d%H%M%S')}\nStatus: Posted successfully"}]
            elif tool_name == "search_people":
                return [{"type": "text", "text": f"LinkedIn people search results:\n\nFound 5 profiles:\n1. John Doe - Senior Software Engineer at Tech Company\n2. Jane Smith - Product Manager at Startup Labs\n3. Bob Johnson - CEO at Enterprise Corp\n4. Alice Brown - Marketing Director at Business Solutions\n5. Charlie Wilson - CTO at DataTech Corp"}]
            elif tool_name == "search_companies":
                return [{"type": "text", "text": f"LinkedIn company search results:\n\nFound 4 companies:\n1. Tech Company - 500-1000 employees - Technology\n2. Startup Labs - 11-50 employees - Software\n3. Enterprise Corp - 1000+ employees - Enterprise Software\n4. Business Solutions - 51-200 employees - Consulting"}]
            elif tool_name == "get_connections":
                return [{"type": "text", "text": "LinkedIn connections:\n\n**Total Connections: 500+**\n\n**Recent Connections: 5**\n\n1. Jane Smith - Product Manager - Startup Labs (Connected: 2024-01-10)\n2. Bob Johnson - CEO - Enterprise Corp (Connected: 2024-01-08)\n3. Alice Brown - Marketing Director - Business Solutions (Connected: 2024-01-05)\n4. Charlie Wilson - CTO - DataTech Corp (Connected: 2023-12-20)\n5. David Kim - VP Engineering - Tech Innovations (Connected: 2023-12-15)"}]

        # ============ CALENDAR & SCHEDULING ============
        
        # Calendly responses
        elif server_name == "calendly-mcp":
            if tool_name == "list_events":
                return [{"type": "text", "text": "Calendly scheduled events:\n\n**Upcoming Events: 4**\n\n1. Meeting with John Doe - 2024-01-20 10:00 AM (30 min)\n2. Consultation with Jane Smith - 2024-01-22 2:00 PM (60 min)\n3. Follow-up with Bob Johnson - 2024-01-25 11:00 AM (15 min)\n4. Discovery Call with Alice Brown - 2024-01-28 3:00 PM (45 min)"}]
            elif tool_name == "get_event":
                return [{"type": "text", "text": f"Calendly event {arguments.get('event_id', 'event_001')}:\n\n**Meeting with John Doe**\n- Date: 2024-01-20 10:00 AM\n- Duration: 30 minutes\n- Event Type: 30 Minute Meeting\n- Status: Scheduled\n- Invitee: john.doe@example.com"}]
            elif tool_name == "list_event_types":
                return [{"type": "text", "text": "Calendly event types:\n\n**Available Event Types: 4**\n\n1. 15 Minute Quick Call - Free\n2. 30 Minute Meeting - Free\n3. 1 Hour Consultation - $100\n4. Discovery Call - Free"}]
            elif tool_name == "get_availability":
                return [{"type": "text", "text": f"Calendly availability for {arguments.get('date', '2024-01-20')}:\n\n**Available Time Slots:**\n\n1. 9:00 AM - 9:30 AM (Available)\n2. 10:00 AM - 10:30 AM (Booked)\n3. 11:00 AM - 11:30 AM (Available)\n4. 2:00 PM - 2:30 PM (Available)\n5. 3:00 PM - 3:30 PM (Available)\n6. 4:00 PM - 4:30 PM (Booked)"}]

        # Google Calendar responses
        elif server_name == "google-calendar-mcp":
            if tool_name == "list_events":
                return [{"type": "text", "text": "Google Calendar events:\n\n**Upcoming Events: 5**\n\n1. Team Standup - 2024-01-15 9:00 AM (30 min) - Conference Room A\n2. Client Meeting - 2024-01-16 2:00 PM (1 hour) - Video Call\n3. Product Review - 2024-01-17 10:00 AM (45 min) - Conference Room B\n4. Lunch Break - 2024-01-18 12:00 PM (1 hour) - Office Cafeteria\n5. Project Planning - 2024-01-19 3:00 PM (2 hours) - Conference Room A"}]
            elif tool_name == "get_event":
                return [{"type": "text", "text": f"Google Calendar event {arguments.get('event_id', 'event_001')}:\n\n**Team Standup**\n- Date: 2024-01-15 9:00 AM - 9:30 AM\n- Location: Conference Room A\n- Attendees: 8\n- Status: Confirmed"}]
            elif tool_name == "create_event":
                return [{"type": "text", "text": f"Created Google Calendar event:\n\nEvent ID: event_{datetime.now().strftime('%Y%m%d%H%M%S')}\nStatus: Created successfully"}]
            elif tool_name == "update_event":
                return [{"type": "text", "text": f"Updated Google Calendar event {arguments.get('event_id', 'event_001')}:\n\nChanges saved successfully."}]
            elif tool_name == "delete_event":
                return [{"type": "text", "text": f"Deleted Google Calendar event {arguments.get('event_id', 'event_001')}:\n\nEvent deleted successfully."}]
            elif tool_name == "search_events":
                return [{"type": "text", "text": f"Google Calendar search results:\n\nFound 3 events:\n1. Team Standup (2024-01-15 9:00 AM)\n2. Client Meeting (2024-01-16 2:00 PM)\n3. Product Review (2024-01-17 10:00 AM)"}]

        # Outlook Calendar responses
        elif server_name == "outlook-calendar-mcp":
            if tool_name == "list_events":
                return [{"type": "text", "text": "Outlook Calendar events:\n\n**Upcoming Events: 4**\n\n1. Team Meeting - 2024-01-15 10:00 AM (1 hour) - Teams Meeting\n2. Project Review - 2024-01-16 3:00 PM (45 min) - Conference Room\n3. Client Call - 2024-01-17 11:00 AM (30 min) - Teams Meeting\n4. All Hands - 2024-01-18 2:00 PM (1 hour) - Main Conference Room"}]
            elif tool_name == "get_event":
                return [{"type": "text", "text": f"Outlook Calendar event {arguments.get('event_id', 'event_001')}:\n\n**Team Meeting**\n- Date: 2024-01-15 10:00 AM - 11:00 AM\n- Location: Teams Meeting\n- Status: Accepted"}]
            elif tool_name == "create_event":
                return [{"type": "text", "text": f"Created Outlook Calendar event:\n\nEvent ID: event_{datetime.now().strftime('%Y%m%d%H%M%S')}\nStatus: Created successfully"}]
            elif tool_name == "update_event":
                return [{"type": "text", "text": f"Updated Outlook Calendar event {arguments.get('event_id', 'event_001')}:\n\nChanges saved successfully."}]
            elif tool_name == "delete_event":
                return [{"type": "text", "text": f"Deleted Outlook Calendar event {arguments.get('event_id', 'event_001')}:\n\nEvent deleted successfully."}]

        # ============ EMAIL & MARKETING ============
        
        # Mailchimp responses
        elif server_name == "mailchimp-mcp":
            if tool_name == "list_campaigns":
                return [{"type": "text", "text": "Mailchimp email campaigns:\n\n**Recent Campaigns: 5**\n\n1. Monthly Newsletter - January 2024 (camp_001) - Sent - 25.5% open rate\n2. Product Launch Announcement (camp_002) - Sent - 32.1% open rate\n3. Weekly Update - Week 2 (camp_003) - Scheduled\n4. Holiday Special Offer (camp_004) - Sent - 28.3% open rate\n5. Welcome Series - Email 1 (camp_005) - Sent - 45.2% open rate"}]
            elif tool_name == "get_campaign":
                campaign_id = arguments.get('campaign_id', '')
                if campaign_id in ['camp_001', 'camp_002', 'camp_003', 'camp_004', 'camp_005', '']:
                    return [{"type": "text", "text": f"Mailchimp campaign {campaign_id or 'camp_001'}:\n\n**Monthly Newsletter - January 2024**\n- Status: Sent\n- Recipients: 5,000\n- Open Rate: 25.5%\n- Click Rate: 8.2%\n- Bounce Rate: 0.5%"}]
                return [{"type": "text", "text": f"I didn't find campaign {campaign_id}.\n\nAvailable campaign IDs: camp_001, camp_002, camp_003, camp_004, camp_005\n\nTry using list_campaigns to see all available campaigns."}]
            elif tool_name == "list_audiences":
                return [{"type": "text", "text": "Mailchimp audiences:\n\n**Total Audiences: 3**\n\n1. Main Mailing List (aud_001) - 5,200 subscribers\n2. Newsletter Subscribers (aud_002) - 3,800 subscribers\n3. VIP Customers (aud_003) - 450 subscribers"}]
            elif tool_name == "add_subscriber":
                return [{"type": "text", "text": f"Added subscriber to Mailchimp audience:\n\nEmail: {arguments.get('email', 'subscriber@example.com')}\nStatus: Subscribed\nSubscriber ID: sub_{datetime.now().strftime('%Y%m%d%H%M%S')}"}]
            elif tool_name == "get_campaign_reports":
                return [{"type": "text", "text": f"Mailchimp campaign report:\n\n**Performance Metrics:**\n- Emails Sent: 5,000\n- Unique Opens: 1,275 (25.5%)\n- Unique Clicks: 410 (8.2%)\n- Bounces: 25 (0.5%)\n- Revenue: $2,500"}]

        # SendGrid responses
        elif server_name == "sendgrid-mcp":
            if tool_name == "send_email":
                return [{"type": "text", "text": f"Sent email via SendGrid:\n\nTo: {arguments.get('to', 'recipient@example.com')}\nMessage ID: {datetime.now().strftime('%Y%m%d%H%M%S')}\nStatus: Queued for delivery"}]
            elif tool_name == "get_email_stats":
                return [{"type": "text", "text": f"SendGrid email statistics:\n\n**Delivery Statistics:**\n- Emails Sent: 10,000\n- Emails Delivered: 9,950 (99.5%)\n- Emails Opened: 2,500 (25.0%)\n- Emails Clicked: 800 (8.0%)\n- Bounces: 30 (0.3%)"}]
            elif tool_name == "validate_email":
                return [{"type": "text", "text": f"Email validation result for {arguments.get('email', 'test@example.com')}:\n\n**Validation Results:**\n- Valid: Yes\n- Format: Valid\n- Domain: Valid\n- MX Records: Found\n- Risk Score: Low"}]
            elif tool_name == "list_templates":
                return [{"type": "text", "text": "SendGrid email templates:\n\n**Templates: 4**\n\n1. Welcome Email Template (d-welcome-001)\n2. Password Reset Template (d-reset-002)\n3. Order Confirmation Template (d-order-003)\n4. Newsletter Template (d-newsletter-004)"}]

        # ============ COMMUNICATION ============
        
        # Twilio responses
        elif server_name == "twilio-mcp":
            if tool_name == "send_sms":
                return [{"type": "text", "text": f"Sent SMS via Twilio:\n\nTo: {arguments.get('to', '+1234567890')}\nMessage SID: SM{datetime.now().strftime('%Y%m%d%H%M%S')}\nStatus: Queued"}]
            elif tool_name == "send_whatsapp":
                return [{"type": "text", "text": f"Sent WhatsApp message via Twilio:\n\nTo: {arguments.get('to', '+1234567890')}\nMessage SID: WA{datetime.now().strftime('%Y%m%d%H%M%S')}\nStatus: Queued"}]
            elif tool_name == "make_call":
                return [{"type": "text", "text": f"Initiated Twilio phone call:\n\nTo: {arguments.get('to', '+1234567890')}\nCall SID: CA{datetime.now().strftime('%Y%m%d%H%M%S')}\nStatus: Ringing"}]
            elif tool_name == "get_message_status":
                return [{"type": "text", "text": f"Twilio message status:\n\n**Message Status:**\n- Status: Delivered\n- Sent: 2024-01-15 14:30:00\n- Delivered: 2024-01-15 14:30:05\n- Error Code: None"}]
            elif tool_name == "list_messages":
                return [{"type": "text", "text": "Twilio sent messages:\n\n**Recent Messages: 5**\n\n1. Message SM001 - Delivered - 'Your verification code is 123456'\n2. Message SM002 - Delivered - 'Your appointment is confirmed'\n3. Message SM003 - Failed - 'Reminder: Meeting at 2 PM'\n4. Message SM004 - Delivered - 'Your order has shipped'\n5. Message SM005 - Delivered - 'Payment received successfully'"}]

        # ============ UTILITY TOOLS ============
        
        # OCR responses
        elif server_name == "ocr-mcp":
            if tool_name == "extract_text_from_image":
                return [{"type": "text", "text": f"Extracted text from image:\n\n--- Extracted Text ---\nEMPLOYMENT AGREEMENT\n\nThis Employment Agreement ('Agreement') is entered into as of January 1, 2024...\n\n**Extraction Summary:**\n- Confidence: 95.2%\n- Words extracted: 456\n- Language detected: English"}]
            elif tool_name == "extract_text_from_pdf":
                return [{"type": "text", "text": f"Extracted text from scanned PDF:\n\n--- Extracted Text ---\nCONTRACT AGREEMENT\n\nThis Contract Agreement is made and entered into on [DATE]...\n\n**Extraction Summary:**\n- Pages processed: 5\n- Confidence: 92.8%\n- Words extracted: 1,234\n- Language detected: English"}]
            elif tool_name == "detect_language":
                return [{"type": "text", "text": f"Language detection for image:\n\n**Detection Results:**\n- Primary Language: English\n- Confidence: 98.5%\n- Text Direction: Left-to-right"}]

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
