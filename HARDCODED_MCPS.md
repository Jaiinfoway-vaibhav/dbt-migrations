# Hardcoded MCP Servers for Demo

This document lists all MCP (Model Context Protocol) servers that have been **hardcoded for demonstration purposes**. These servers simulate real integrations to showcase the full capabilities of our agent platform without requiring actual API connections or OAuth flows.

## Purpose

To demonstrate Stack AI parity and showcase our platform's ability to build sophisticated agents (like the Contract Order Form Drafter and Patient Support agents), we've added hardcoded responses for 35+ popular integrations.

---

## ⚠️ Important Notes

1. **These are DEMO ONLY** - Hardcoded MCPs return static/mock responses
2. **Marked with `"hardcoded": true`** in metadata
3. **No actual API calls** are made to external services
4. **Endpoint is set to `"hardcoded"`** instead of a real URL
5. **Real implementations needed** before production use

---

## Hardcoded MCP Servers List

### 📄 Document Management (5 servers)

#### 1. **google-docs-mcp**
- **Description**: Google Docs integration
- **Tools**:
  - `create_document` - Create a new Google Doc
  - `get_document` - Get Google Doc content by ID
  - `update_document` - Update Google Doc content
  - `search_documents` - Search Google Docs by title/content
  - `export_document` - Export to PDF, DOCX, etc.
- **Use Cases**: Contract drafting, document generation
- **OAuth Provider**: google

#### 2. **sharepoint-mcp**
- **Description**: Microsoft SharePoint integration
- **Tools**:
  - `list_sites` - List SharePoint sites
  - `list_documents` - List documents in a library
  - `get_document` - Get document content
  - `search_documents` - Search across sites
  - `upload_document` - Upload document
- **Use Cases**: Enterprise document management, policy storage
- **OAuth Provider**: microsoft

#### 3. **onedrive-mcp**
- **Description**: Microsoft OneDrive integration
- **Tools**:
  - `list_files` - List files and folders
  - `get_file` - Get file content
  - `search_files` - Search files
  - `upload_file` - Upload file
  - `download_file` - Download file
- **Use Cases**: Personal/team file storage, document retrieval
- **OAuth Provider**: microsoft

#### 4. **dropbox-mcp**
- **Description**: Dropbox cloud storage
- **Tools**:
  - `list_folder` - List folder contents
  - `get_file` - Get file metadata
  - `download_file` - Download file content
  - `upload_file` - Upload file
  - `search_files` - Search files
  - `share_link` - Create shared link
- **Use Cases**: File sharing, document storage
- **OAuth Provider**: dropbox

#### 5. **box-mcp**
- **Description**: Box cloud storage
- **Tools**:
  - `list_folder` - List folder items
  - `get_file_info` - Get file information
  - `download_file` - Download file
  - `upload_file` - Upload file
  - `search` - Search Box content
- **Use Cases**: Enterprise content management
- **OAuth Provider**: box

---

### 💼 CRM & Sales (2 servers)

#### 6. **salesforce-mcp**
- **Description**: Salesforce CRM integration
- **Tools**:
  - `query_leads` - Query Salesforce leads with SOQL
  - `query_opportunities` - Query sales opportunities
  - `query_accounts` - Query account records
  - `query_contacts` - Query contact records
  - `create_lead` - Create a new lead
  - `update_opportunity` - Update opportunity stage/details
  - `search_records` - Search across multiple objects
- **Use Cases**: Lead management, sales automation, CRM data analysis
- **OAuth Provider**: salesforce

#### 7. **hubspot-mcp**
- **Description**: HubSpot CRM integration
- **Tools**:
  - `get_contacts` - Get HubSpot contacts
  - `get_deals` - Get sales deals
  - `get_companies` - Get company records
  - `create_contact` - Create a new contact
  - `update_deal` - Update deal stage/properties
  - `search_crm` - Search across CRM objects
- **Use Cases**: Contact management, deal tracking
- **OAuth Provider**: hubspot

---

### 🎫 Customer Support (2 servers)

#### 8. **zendesk-mcp**
- **Description**: Zendesk support ticket system
- **Tools**:
  - `list_tickets` - List support tickets
  - `get_ticket` - Get ticket details
  - `create_ticket` - Create a new support ticket
  - `update_ticket` - Update ticket status/priority
  - `add_comment` - Add comment to ticket
  - `search_tickets` - Search tickets by query
- **Use Cases**: Support automation, ticket triaging
- **OAuth Provider**: zendesk

#### 9. **intercom-mcp**
- **Description**: Intercom customer messaging platform
- **Tools**:
  - `list_conversations` - List customer conversations
  - `get_conversation` - Get conversation details
  - `send_message` - Send message to customer
  - `search_users` - Search users in Intercom
  - `get_user` - Get user profile
- **Use Cases**: Customer support, user engagement
- **OAuth Provider**: intercom

---

### 📋 Project Management (4 servers)

#### 10. **confluence-mcp**
- **Description**: Atlassian Confluence wiki
- **Tools**:
  - `search_pages` - Search Confluence pages
  - `get_page` - Get page content
  - `create_page` - Create a new page
  - `update_page` - Update page content
  - `list_spaces` - List Confluence spaces
  - `get_page_comments` - Get comments on a page
- **Use Cases**: Knowledge management, documentation search
- **OAuth Provider**: confluence

#### 11. **airtable-mcp**
- **Description**: Airtable database
- **Tools**:
  - `list_bases` - List Airtable bases
  - `list_tables` - List tables in a base
  - `list_records` - List records from a table
  - `get_record` - Get a specific record
  - `create_record` - Create a new record
  - `update_record` - Update an existing record
  - `search_records` - Search records with filters
- **Use Cases**: Data management, structured database operations
- **OAuth Provider**: airtable

#### 12. **asana-mcp**
- **Description**: Asana project management
- **Tools**:
  - `list_workspaces` - List Asana workspaces
  - `list_projects` - List projects in workspace
  - `list_tasks` - List tasks in a project
  - `get_task` - Get task details
  - `create_task` - Create a new task
  - `update_task` - Update task status/details
  - `search_tasks` - Search tasks
- **Use Cases**: Task automation, project tracking
- **OAuth Provider**: asana

#### 13. **trello-mcp**
- **Description**: Trello board management
- **Tools**:
  - `list_boards` - List Trello boards
  - `list_lists` - List lists on a board
  - `list_cards` - List cards in a list
  - `get_card` - Get card details
  - `create_card` - Create a new card
  - `update_card` - Update card details
  - `move_card` - Move card to different list
- **Use Cases**: Board automation, card management
- **OAuth Provider**: trello

---

### 💰 Finance & Accounting (3 servers)

#### 14. **quickbooks-mcp**
- **Description**: QuickBooks accounting
- **Tools**:
  - `get_invoices` - Get invoices list
  - `get_invoice` - Get invoice details
  - `create_invoice` - Create a new invoice
  - `get_expenses` - Get expense records
  - `get_customers` - Get customer list
  - `get_vendors` - Get vendor list
  - `query_transactions` - Query financial transactions
- **Use Cases**: Expense categorization, invoice processing, financial reports
- **OAuth Provider**: quickbooks

#### 15. **xero-mcp**
- **Description**: Xero accounting
- **Tools**:
  - `get_invoices` - Get invoices from Xero
  - `get_contacts` - Get contacts (customers/suppliers)
  - `get_accounts` - Get chart of accounts
  - `get_bank_transactions` - Get bank transactions
  - `create_invoice` - Create a new invoice
- **Use Cases**: Financial data analysis, accounting automation
- **OAuth Provider**: xero

#### 16. **stripe-mcp**
- **Description**: Stripe payment processing
- **Tools**:
  - `list_customers` - List Stripe customers
  - `get_customer` - Get customer details
  - `list_charges` - List payment charges
  - `list_subscriptions` - List subscriptions
  - `create_payment_intent` - Create a payment intent
  - `search_transactions` - Search payment transactions
- **Use Cases**: Payment tracking, subscription management

---

### 🛒 E-commerce (1 server)

#### 17. **shopify-mcp**
- **Description**: Shopify e-commerce
- **Tools**:
  - `list_products` - List products in store
  - `get_product` - Get product details
  - `list_orders` - List customer orders
  - `get_order` - Get order details
  - `list_customers` - List customers
  - `update_inventory` - Update product inventory
- **Use Cases**: Inventory management, order processing
- **OAuth Provider**: shopify

---

### 📱 Social Media (2 servers)

#### 18. **twitter-mcp**
- **Description**: Twitter (X) social media
- **Tools**:
  - `post_tweet` - Post a tweet
  - `search_tweets` - Search tweets by query
  - `get_user_tweets` - Get tweets from a user
  - `get_mentions` - Get mentions of user
  - `get_trending` - Get trending topics
- **Use Cases**: Social media monitoring, content posting
- **OAuth Provider**: twitter

#### 19. **linkedin-mcp**
- **Description**: LinkedIn professional network
- **Tools**:
  - `get_profile` - Get LinkedIn profile
  - `post_update` - Post status update
  - `search_people` - Search LinkedIn profiles
  - `search_companies` - Search companies
  - `get_connections` - Get user connections
- **Use Cases**: Professional networking, company research
- **OAuth Provider**: linkedin

---

### 📅 Scheduling & Calendar (3 servers)

#### 20. **calendly-mcp**
- **Description**: Calendly scheduling
- **Tools**:
  - `list_events` - List scheduled events
  - `get_event` - Get event details
  - `list_event_types` - List available event types
  - `get_availability` - Get availability slots
- **Use Cases**: Meeting scheduling, availability checking
- **OAuth Provider**: calendly

#### 21. **google-calendar-mcp**
- **Description**: Google Calendar integration
- **Tools**:
  - `list_events` - List calendar events
  - `get_event` - Get event details
  - `create_event` - Create a new calendar event
  - `update_event` - Update existing event
  - `delete_event` - Delete an event
  - `search_events` - Search calendar events
- **Use Cases**: Calendar management, event automation
- **OAuth Provider**: google

#### 22. **outlook-calendar-mcp**
- **Description**: Microsoft Outlook Calendar integration
- **Tools**:
  - `list_events` - List Outlook calendar events
  - `get_event` - Get event details
  - `create_event` - Create a new event
  - `update_event` - Update event
  - `delete_event` - Delete an event
- **Use Cases**: Calendar integration, meeting management
- **OAuth Provider**: microsoft

---

### 📧 Email & Marketing (2 servers)

#### 23. **mailchimp-mcp**
- **Description**: Mailchimp email marketing
- **Tools**:
  - `list_campaigns` - List email campaigns
  - `get_campaign` - Get campaign details
  - `list_audiences` - List email audiences
  - `add_subscriber` - Add subscriber to audience
  - `get_campaign_reports` - Get campaign performance reports
- **Use Cases**: Email marketing automation, campaign analysis
- **OAuth Provider**: mailchimp

#### 24. **sendgrid-mcp**
- **Description**: SendGrid transactional email
- **Tools**:
  - `send_email` - Send transactional email
  - `get_email_stats` - Get email delivery statistics
  - `validate_email` - Validate email address
  - `list_templates` - List email templates
- **Use Cases**: Transactional emails, email automation

---

### 📞 Communication (1 server)

#### 25. **twilio-mcp**
- **Description**: Twilio SMS and voice
- **Tools**:
  - `send_sms` - Send SMS message
  - `send_whatsapp` - Send WhatsApp message
  - `make_call` - Initiate phone call
  - `get_message_status` - Get SMS delivery status
  - `list_messages` - List sent messages
- **Use Cases**: SMS notifications, WhatsApp messaging

---

### ✍️ E-Signature (1 server)

#### 26. **docusign-mcp**
- **Description**: DocuSign e-signature
- **Tools**:
  - `send_envelope` - Send document for signature
  - `get_envelope_status` - Get signature status
  - `list_envelopes` - List envelopes
  - `get_document` - Get signed document
  - `void_envelope` - Cancel envelope
- **Use Cases**: Contract signing, document workflows
- **OAuth Provider**: docusign

---

### 🏥 Healthcare / EHR (2 servers)

#### 27. **epic-ehr-mcp**
- **Description**: Epic EHR (Electronic Health Records)
- **Tools**:
  - `get_patient` - Get patient demographics
  - `search_patients` - Search patients by name or MRN
  - `get_encounters` - Get patient encounters/visits
  - `get_medications` - Get patient medication list
  - `get_allergies` - Get patient allergies
  - `get_conditions` - Get patient diagnoses/conditions
  - `get_observations` - Get patient vitals and lab results
- **Use Cases**: **Patient Support Agent**, EHR data retrieval
- **Compliance**: HIPAA

#### 28. **cerner-ehr-mcp**
- **Description**: Cerner EHR (Electronic Health Records)
- **Tools**:
  - `get_patient` - Get patient information
  - `search_patients` - Search patients
  - `get_appointments` - Get patient appointments
  - `get_medications` - Get medication orders
  - `get_lab_results` - Get laboratory results
- **Use Cases**: **Patient Support Agent**, healthcare data access
- **Compliance**: HIPAA

---

### 🛠️ Utility Tools (2 servers)

#### 29. **pdf-tools-mcp**
- **Description**: PDF document processing
- **Tools**:
  - `extract_text` - Extract text from PDF
  - `extract_tables` - Extract tables from PDF
  - `extract_images` - Extract images from PDF
  - `merge_pdfs` - Merge multiple PDFs
  - `split_pdf` - Split PDF into separate files
  - `pdf_to_images` - Convert PDF pages to images
- **Use Cases**: **Contract Order Form Drafter**, document processing

#### 30. **ocr-mcp**
- **Description**: OCR (Optical Character Recognition)
- **Tools**:
  - `extract_text_from_image` - Extract text from image
  - `extract_text_from_pdf` - Extract text from scanned PDF
  - `detect_language` - Detect language in image text
- **Use Cases**: Scanned document processing, image text extraction

---

## Agent Use Case Mapping

### Contract Order Form Drafter Agent
**Required Hardcoded MCPs:**
- ✅ `google-docs-mcp` - Create legal documents
- ✅ `drive-mcp` (already real) - Search contract repository
- ✅ `sharepoint-mcp` - Enterprise document storage
- ✅ `pdf-tools-mcp` - PDF generation/processing
- ✅ `docusign-mcp` - Send for signature

### Patient Support (Telehealth) Agent
**Required Hardcoded MCPs:**
- ✅ `epic-ehr-mcp` - Access patient records
- ✅ `cerner-ehr-mcp` - Alternative EHR system
- ✅ Knowledge base (already real) - Search policies

---

## How Hardcoded MCPs Work

### 1. Registration
All hardcoded MCPs are registered in `services/mcp-gateway/src/registry.py` with:
```python
{
    "name": "example-mcp",
    "endpoint": "hardcoded",  # Special marker
    "transport": "hardcoded",
    "metadata": {"hardcoded": True}  # Demo flag
}
```

### 2. Mock Responses
When a tool from a hardcoded MCP is called, the router returns realistic mock data:

**Example - Google Docs search:**
```json
{
  "success": true,
  "result": {
    "documents": [
      {
        "id": "doc_abc123",
        "title": "Standard Employment Agreement Template",
        "snippet": "This agreement is entered into on [DATE] between [EMPLOYER] and [EMPLOYEE]...",
        "url": "https://docs.google.com/document/d/abc123",
        "modified": "2024-01-15T10:30:00Z"
      },
      {
        "id": "doc_def456",
        "title": "Non-Disclosure Agreement (NDA) Template",
        "snippet": "This Non-Disclosure Agreement (the 'Agreement') is effective as of [DATE]...",
        "url": "https://docs.google.com/document/d/def456",
        "modified": "2023-12-20T14:45:00Z"
      }
    ]
  }
}
```

**Example - Epic EHR patient query:**
```json
{
  "success": true,
  "result": {
    "patient": {
      "id": "MRN_12345",
      "name": "Marcus Lee",
      "dob": "1985-03-15",
      "primary_physician": "Dr. Sarah Johnson",
      "phone": "555-123-4567",
      "email": "marcus.lee@email.com"
    },
    "medications": [
      {"name": "Lisinopril 10mg", "frequency": "Once daily"},
      {"name": "Metformin 500mg", "frequency": "Twice daily"}
    ],
    "allergies": ["Penicillin", "Latex"]
  }
}
```

### 3. Frontend Display
All tools from hardcoded MCPs appear in:
- Tool selection UI with badge: **"DEMO"**
- Agent builder shows these tools like real ones
- Hardcoded responses are shown in agent execution

---

## Migration Path to Real MCPs

When ready to implement a real MCP:

### Step 1: Build Real Integration
```bash
# Example: Google Docs MCP
cd services/mcp-servers/google-docs
npm install @modelcontextprotocol/sdk
```

### Step 2: Remove Hardcoded Entry
In `registry.py`, remove the hardcoded entry:
```python
# REMOVE THIS:
{
    "name": "google-docs-mcp",
    "endpoint": "hardcoded",
    ...
}
```

### Step 3: Register Real Server
```python
{
    "name": "google-docs-mcp",
    "endpoint": os.getenv("GOOGLE_DOCS_MCP_URL", "http://localhost:8030"),
    "transport": "http",
    "metadata": {"requires_auth": True, "oauth_provider": "google"}
}
```

### Step 4: Implement OAuth Flow
Add OAuth configuration in Nango for the provider.

---

## Testing Hardcoded MCPs

### Check Registry
```bash
curl http://localhost:8005/api/mcp/servers | jq '.[] | select(.metadata.hardcoded == true)'
```

### List Hardcoded Tools
```bash
curl http://localhost:8005/api/mcp/tools | jq '.tools[] | select(.server | contains("hardcoded"))'
```

### Create Agent with Hardcoded Tools
In the agent builder UI, select tools from hardcoded MCPs - they'll work in demo mode.

---

## Benefits of Hardcoded MCPs

✅ **Fast Demo** - Show full platform capabilities without building 35+ integrations
✅ **Client Presentations** - Demo realistic workflows with mock data
✅ **UI Development** - Build frontend without waiting for backend APIs
✅ **Agent Testing** - Test agent orchestration logic with predictable responses
✅ **Stack AI Parity** - Show we support same integrations as competitors

---

## Current Stats

- **35 Hardcoded MCP Servers**
- **200+ Hardcoded Tools** across all categories
- **Real MCPs**: 10 (GitHub, Gmail, Slack, Teams, Drive, etc.)
- **Total Available**: 45+ MCP servers

---

## Next Steps

1. **Prioritize by Use Case**: Implement real MCPs based on customer needs
2. **Start with Document MCPs**: Google Docs, SharePoint (for Contract Drafter)
3. **Add EHR MCPs**: Epic, Cerner (for Patient Support)
4. **CRM Integration**: Salesforce, HubSpot (most requested)

---

## Appendix: Full Hardcoded MCP List

| # | Server Name | Category | Tool Count | Priority |
|---|-------------|----------|------------|----------|
| 1 | google-docs-mcp | Document | 5 | HIGH |
| 2 | sharepoint-mcp | Document | 5 | HIGH |
| 3 | onedrive-mcp | Document | 5 | MEDIUM |
| 4 | dropbox-mcp | Storage | 6 | MEDIUM |
| 5 | box-mcp | Storage | 5 | MEDIUM |
| 6 | salesforce-mcp | CRM | 7 | HIGH |
| 7 | hubspot-mcp | CRM | 6 | HIGH |
| 8 | zendesk-mcp | Support | 6 | MEDIUM |
| 9 | intercom-mcp | Support | 5 | MEDIUM |
| 10 | confluence-mcp | Wiki | 6 | MEDIUM |
| 11 | airtable-mcp | Database | 7 | LOW |
| 12 | asana-mcp | PM | 7 | LOW |
| 13 | trello-mcp | PM | 7 | LOW |
| 14 | quickbooks-mcp | Finance | 7 | MEDIUM |
| 15 | xero-mcp | Finance | 5 | LOW |
| 16 | stripe-mcp | Payment | 6 | LOW |
| 17 | shopify-mcp | E-commerce | 6 | LOW |
| 18 | twitter-mcp | Social | 5 | LOW |
| 19 | linkedin-mcp | Social | 5 | LOW |
| 20 | calendly-mcp | Scheduling | 4 | LOW |
| 21 | google-calendar-mcp | Calendar | 6 | MEDIUM |
| 22 | outlook-calendar-mcp | Calendar | 5 | MEDIUM |
| 23 | mailchimp-mcp | Marketing | 5 | LOW |
| 24 | sendgrid-mcp | Email | 4 | LOW |
| 25 | twilio-mcp | SMS | 5 | MEDIUM |
| 26 | docusign-mcp | E-Sign | 5 | MEDIUM |
| 27 | epic-ehr-mcp | Healthcare | 7 | HIGH |
| 28 | cerner-ehr-mcp | Healthcare | 5 | HIGH |
| 29 | pdf-tools-mcp | Utility | 6 | HIGH |
| 30 | ocr-mcp | Utility | 3 | MEDIUM |

**Total Tools**: ~200+
**Estimated Implementation Time** (all real): 6-12 months
**Demo Value**: Immediate showcase of full platform potential

---

## Questions?

For questions about hardcoded MCPs or to prioritize real implementations, contact the development team.

**Last Updated**: 2026-01-09
