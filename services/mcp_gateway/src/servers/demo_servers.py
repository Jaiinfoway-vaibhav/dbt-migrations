"""
Demo MCP Servers - Hardcoded for Demonstration

These servers return mock/demo data to showcase platform capabilities.
They are NOT for production use and should be replaced with real implementations.

IMPORTANT: All demo servers have:
- endpoint: "hardcoded"
- transport: "hardcoded"
- metadata.hardcoded: True
"""

# Demo servers - keeping only essential ones for UI demonstration
# The full list of 30+ demo servers has been moved to a separate archive
DEMO_SERVERS = [
    # Document Management Demos
    {
        "name": "google-docs-mcp",
        "version": "1.0.0",
        "description": "Google Docs integration - DEMO ONLY",
        "endpoint": "hardcoded",
        "transport": "hardcoded",
        "tools": [
            {"name": "create_document", "description": "Create a new Google Doc"},
            {"name": "get_document", "description": "Get Google Doc content by ID"},
            {"name": "update_document", "description": "Update Google Doc content"},
            {"name": "search_documents", "description": "Search Google Docs"},
            {"name": "export_document", "description": "Export to PDF, DOCX"},
        ],
        "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "google", "hardcoded": True, "tier": "demo"},
    },
    {
        "name": "sharepoint-mcp",
        "version": "1.0.0",
        "description": "Microsoft SharePoint - DEMO ONLY",
        "endpoint": "hardcoded",
        "transport": "hardcoded",
        "tools": [
            {"name": "list_sites", "description": "List SharePoint sites"},
            {"name": "list_documents", "description": "List documents in library"},
            {"name": "get_document", "description": "Get document content"},
            {"name": "search_documents", "description": "Search documents"},
            {"name": "upload_document", "description": "Upload document"},
        ],
        "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "microsoft", "hardcoded": True, "tier": "demo"},
    },
    # CRM Demos
    {
        "name": "salesforce-mcp",
        "version": "1.0.0",
        "description": "Salesforce CRM - DEMO ONLY",
        "endpoint": "hardcoded",
        "transport": "hardcoded",
        "tools": [
            {"name": "query_leads", "description": "Query Salesforce leads"},
            {"name": "query_opportunities", "description": "Query opportunities"},
            {"name": "query_accounts", "description": "Query accounts"},
            {"name": "create_lead", "description": "Create a new lead"},
            {"name": "search_records", "description": "Search records"},
        ],
        "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "salesforce", "hardcoded": True, "tier": "demo"},
    },
    {
        "name": "hubspot-mcp",
        "version": "1.0.0",
        "description": "HubSpot CRM - DEMO ONLY",
        "endpoint": "hardcoded",
        "transport": "hardcoded",
        "tools": [
            {"name": "get_contacts", "description": "Get HubSpot contacts"},
            {"name": "get_deals", "description": "Get sales deals"},
            {"name": "create_contact", "description": "Create a contact"},
            {"name": "search_crm", "description": "Search CRM objects"},
        ],
        "metadata": {"category": "integration", "requires_auth": True, "oauth_provider": "hubspot", "hardcoded": True, "tier": "demo"},
    },
    # Utility Demos
    {
        "name": "pdf-tools-mcp",
        "version": "1.0.0",
        "description": "PDF processing tools - DEMO ONLY",
        "endpoint": "hardcoded",
        "transport": "hardcoded",
        "tools": [
            {"name": "extract_text", "description": "Extract text from PDF"},
            {"name": "extract_tables", "description": "Extract tables from PDF"},
            {"name": "merge_pdfs", "description": "Merge multiple PDFs"},
            {"name": "split_pdf", "description": "Split PDF into pages"},
        ],
        "metadata": {"category": "utility", "hardcoded": True, "tier": "demo"},
    },
]

# Note: Additional demo servers (zendesk, intercom, confluence, airtable, asana, 
# trello, quickbooks, xero, stripe, shopify, twitter, linkedin, calendly, 
# mailchimp, sendgrid, twilio, docusign, dropbox, box, epic-ehr, cerner-ehr, ocr)
# have been removed to reduce complexity. They can be added back when needed.

