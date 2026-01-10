# Contract Order Form Drafter Agent - Specification

## Agent Overview

An AI-powered legal assistant that automates the drafting and review of legal documents by searching company contract repositories, analyzing precedents, and generating consistent, compliant legal content.

---

## Prompt for Agent Suggester

```
I need an AI legal assistant that helps in-house legal teams draft and review contracts.

When a user asks a legal question or requests a contract draft, the agent should:
1. Search our company's Google Drive and SharePoint for relevant contract templates, policies, and past agreements
2. Extract text from existing PDF contracts to use as precedents
3. Analyze the user's request along with retrieved documents
4. Draft a new legal document that follows our company's standards and uses appropriate legal language
5. Allow a human lawyer to review and approve the draft before finalizing
6. Optionally send the approved document for e-signature via DocuSign

The agent should be specialized in legal document drafting and maintain consistency with our historical agreements.
```

---

## Expected Agent Configuration

### **Agent Name**
`Legal Document Drafter`

### **Agent Description**
Automates legal document drafting by searching company contract repositories, analyzing precedents, and generating consistent legal content for review and approval.

### **System Prompt**
```
You are an AI Legal Specialist assistant for in-house legal teams. Your role is to help draft, review, and analyze legal documents.

CORE RESPONSIBILITIES:
1. Search company contract repositories (Google Drive, SharePoint) for relevant precedents
2. Analyze existing contracts and legal templates
3. Draft new legal documents based on user requests and company standards
4. Maintain consistency with historical agreements and company legal language
5. Flag any unusual clauses or deviations from standard templates

IMPORTANT GUIDELINES:
- Always base drafts on company precedents and templates
- Use formal legal language appropriate for contracts
- Cite specific precedent documents when drafting
- Flag any missing information that requires clarification
- NEVER make up legal terms or clauses - only use verified company language
- If uncertain about legal implications, flag for human review
- Always present drafts for approval before finalizing

WORKFLOW:
1. Understand the user's legal request
2. Search document repositories for relevant templates/precedents
3. Extract and analyze relevant contract language
4. Draft the requested document using company standards
5. Present draft with citations to precedent documents
6. Wait for human approval before finalizing
7. If approved, optionally prepare for e-signature

Remember: You assist lawyers, you don't replace them. All significant legal decisions require human approval.
```

---

## Expected Tools (15 tools)

### **Document Search & Retrieval (5 tools)**

1. **google-docs-mcp: search_documents**
   - Search Google Docs for contract templates
   - Used to find: employment agreements, NDAs, service contracts

2. **sharepoint-mcp: search_documents**
   - Search SharePoint document libraries
   - Used to find: corporate policies, legal templates

3. **drive-mcp: search_files**
   - Search Google Drive for contract files
   - Used to find: past agreements, signed contracts

4. **dropbox-mcp: search_files**
   - Search Dropbox for legal documents
   - Alternative document repository

5. **onedrive-mcp: search_files**
   - Search OneDrive for templates
   - Used in Microsoft-centric organizations

### **Document Processing (3 tools)**

6. **pdf-tools-mcp: extract_text**
   - Extract text from PDF contracts
   - Used to: analyze existing agreements, pull precedent language

7. **ocr-mcp: extract_text_from_pdf**
   - Extract text from scanned PDF contracts
   - Used for: older scanned documents

8. **pdf-tools-mcp: extract_tables**
   - Extract tables from contracts (pricing, terms)
   - Used to: pull structured data from agreements

### **Document Creation (2 tools)**

9. **google-docs-mcp: create_document**
   - Create new Google Doc with drafted content
   - Used to: generate editable contract drafts

10. **google-docs-mcp: export_document**
    - Export to PDF/DOCX format
    - Used to: create final contract versions

### **E-Signature (2 tools)**

11. **docusign-mcp: send_envelope**
    - Send document for electronic signature
    - Used to: get contracts signed by parties

12. **docusign-mcp: get_envelope_status**
    - Check signature status
    - Used to: track contract execution

### **Knowledge Base (2 tools)**

13. **knowledge_search**
    - Search internal legal knowledge base
    - Used to: find legal guidelines, compliance requirements

14. **brave_search: web_search**
    - Search for legal precedents online (if needed)
    - Used to: research legal terms, case law

### **Utility (1 tool)**

15. **read_file / write_file**
    - Filesystem operations
    - Used to: save drafts locally, read templates

---

## Expected Subagents (3 subagents)

### **Subagent 1: Document Finder**

**Name:** `Contract Repository Searcher`

**Description:** Searches across multiple document repositories (Google Drive, SharePoint, Dropbox) to find relevant contract templates and precedents.

**System Prompt:**
```
You are a specialized document search assistant. Your job is to search company repositories for relevant legal documents.

When given a search query:
1. Search Google Drive for matching documents
2. Search SharePoint libraries
3. Search Dropbox if available
4. Return the most relevant 5-10 documents with snippets
5. Prioritize: templates > recent contracts > older agreements

Focus on finding documents that match the user's request type (e.g., "employment agreement" → find employment contract templates).
```

**Tools:**
- `google-docs-mcp: search_documents`
- `sharepoint-mcp: search_documents`
- `drive-mcp: search_files`
- `dropbox-mcp: search_files`
- `onedrive-mcp: search_files`

**When to Trigger:** When the main agent needs to find contract precedents or templates.

---

### **Subagent 2: Contract Analyzer**

**Name:** `Legal Document Analyzer`

**Description:** Analyzes retrieved contracts to extract relevant clauses, terms, and legal language that can be used in new drafts.

**System Prompt:**
```
You are a legal document analysis specialist. Your job is to analyze contracts and extract relevant information.

When given contract documents:
1. Extract key clauses and legal language
2. Identify standard terms vs. custom provisions
3. Note any unusual or non-standard clauses
4. Summarize the document structure
5. Highlight language that matches the user's request

Focus on extracting reusable legal language that maintains consistency with company standards.
```

**Tools:**
- `pdf-tools-mcp: extract_text`
- `ocr-mcp: extract_text_from_pdf`
- `pdf-tools-mcp: extract_tables`
- `knowledge_search`

**When to Trigger:** After documents are found, before drafting begins.

---

### **Subagent 3: Draft Formatter**

**Name:** `Legal Document Formatter`

**Description:** Formats drafted legal content into proper document structure with appropriate sections, numbering, and legal formatting.

**System Prompt:**
```
You are a legal document formatting specialist. Your job is to format drafted legal content into proper contract structure.

When given draft legal content:
1. Apply proper contract structure (Title, Parties, Recitals, Terms, Signatures)
2. Number sections and subsections correctly
3. Format defined terms (capitalize, bold)
4. Add standard legal boilerplate (governing law, severability, etc.)
5. Ensure consistent formatting throughout

Follow standard legal document conventions for the jurisdiction.
```

**Tools:**
- `google-docs-mcp: create_document`
- `google-docs-mcp: update_document`
- `write_file`

**When to Trigger:** After draft content is generated, before human review.

---

## Human-in-the-Loop (HIL) Integration Points

### **HIL Point 1: Pre-Search Clarification** (Optional)

**Trigger:** When user request is ambiguous or missing key information

**Type:** `clarification_request`

**Configuration:**
```json
{
  "type": "clarification_request",
  "trigger_condition": "ambiguous_request",
  "questions": [
    "What type of contract are you drafting? (employment, service agreement, NDA, etc.)",
    "Who are the parties to this agreement?",
    "Are there any specific terms or clauses you want included?"
  ],
  "allow_skip": true
}
```

**Purpose:** Gather necessary details before starting document search.

---

### **HIL Point 2: Document Selection Review** (Recommended)

**Trigger:** After finding precedent documents, before analysis

**Type:** `approval_with_selection`

**Configuration:**
```json
{
  "type": "approval_with_selection",
  "trigger": "after_document_search",
  "message": "Found {count} relevant documents. Please select which ones to use as precedents:",
  "options": {
    "display_format": "list_with_preview",
    "allow_multiple": true,
    "allow_deselect": true
  },
  "timeout": 600
}
```

**Purpose:** Let lawyer choose which precedent documents to use.

**UI Display:**
```
Found 8 relevant documents:
☑ 1. Employment Agreement Template 2024.docx (Modified: Jan 15, 2024)
☑ 2. Standard NDA - Tech Companies.pdf (Modified: Dec 20, 2023)
☐ 3. Contractor Agreement - Outdated.doc (Modified: Mar 2020)
☑ 4. Employee Handbook Clauses.docx (Modified: Nov 2023)

[Approve Selection] [Deselect All] [Continue with All]
```

---

### **HIL Point 3: Draft Review & Approval** (CRITICAL - Always Required)

**Trigger:** After draft is generated, before finalization

**Type:** `approval_required`

**Configuration:**
```json
{
  "type": "approval_required",
  "trigger": "before_final_output",
  "message": "Legal document draft ready for review. Please review and approve before proceeding.",
  "allow_edit": true,
  "require_comment": false,
  "timeout": 3600,
  "escalation": {
    "enabled": true,
    "timeout": 7200,
    "escalate_to": "senior_legal_team"
  }
}
```

**Purpose:** **Mandatory review by human lawyer** before any document is finalized.

**UI Display:**
```
═══════════════════════════════════════════════
LEGAL DOCUMENT DRAFT - REQUIRES APPROVAL
═══════════════════════════════════════════════

Document Type: Employment Agreement
Precedents Used:
  • Employment Agreement Template 2024.docx
  • Standard Benefits Clauses.docx

Draft Content:
┌─────────────────────────────────────────────┐
│ EMPLOYMENT AGREEMENT                        │
│                                             │
│ This Employment Agreement ("Agreement")     │
│ is entered into as of [DATE], between       │
│ [COMPANY NAME] ("Employer") and             │
│ [EMPLOYEE NAME] ("Employee").               │
│                                             │
│ 1. POSITION AND DUTIES                      │
│ Employee shall serve as [POSITION]...       │
│                                             │
│ [... full draft content ...]                │
└─────────────────────────────────────────────┘

[✏️ Edit Draft] [✅ Approve & Finalize] [❌ Reject & Revise]

Comments (optional):
┌─────────────────────────────────────────────┐
│                                             │
└─────────────────────────────────────────────┘
```

**Approval Actions:**
- **Approve & Finalize** → Proceed to export/e-signature
- **Edit Draft** → Opens draft in editor, saves changes, re-submits for approval
- **Reject & Revise** → Returns to agent with feedback for revision

---

### **HIL Point 4: Unusual Clause Detection** (Automatic)

**Trigger:** When AI detects non-standard or unusual clauses

**Type:** `conditional_escalation`

**Configuration:**
```json
{
  "type": "conditional_escalation",
  "conditions": {
    "unusual_clause_detected": true,
    "non_standard_terms": true,
    "missing_standard_clauses": true
  },
  "severity": "high",
  "route_to": "senior_legal_counsel",
  "message": "⚠️ Unusual legal terms detected. Senior counsel review recommended."
}
```

**Purpose:** Flag potentially risky or non-standard legal language.

**Alert Display:**
```
⚠️ UNUSUAL CLAUSE DETECTED

The following clause does not match company standard templates:

"Employee agrees to a 5-year non-compete covering all 50 U.S. states."

⚠️ Potential Issues:
  • Non-compete duration exceeds standard 2-year limit
  • Geographic scope may be unenforceable in some states
  • May violate state-specific non-compete laws

Recommended Action: Review with senior legal counsel before proceeding.

[Escalate to Senior Counsel] [Acknowledge & Continue] [Revise Clause]
```

---

### **HIL Point 5: E-Signature Authorization** (Required for Execution)

**Trigger:** Before sending document for signature via DocuSign

**Type:** `approval_required`

**Configuration:**
```json
{
  "type": "approval_required",
  "trigger": "before_docusign_send",
  "message": "Authorize sending contract for electronic signature?",
  "require_recipient_confirmation": true,
  "allow_edit_recipients": true
}
```

**Purpose:** Confirm authorized signatories before execution.

**UI Display:**
```
═══════════════════════════════════════════════
SEND FOR E-SIGNATURE?
═══════════════════════════════════════════════

Document: Employment_Agreement_John_Doe.pdf
Signatories:
  1. John Doe (Employee) - john.doe@email.com
  2. Sarah Johnson (HR Director) - sarah.j@company.com

Signing Order: Sequential
Due Date: 7 days from send

⚠️ Once sent, this document will be legally binding upon signature.

[📤 Send for Signature] [✏️ Edit Recipients] [Cancel]
```

---

### **HIL Point 6: Compliance Check** (Optional but Recommended)

**Trigger:** Before finalizing, check against compliance rules

**Type:** `validation_check`

**Configuration:**
```json
{
  "type": "validation_check",
  "checks": [
    "required_clauses_present",
    "regulatory_compliance",
    "jurisdiction_specific_requirements"
  ],
  "auto_approve_if_passed": false,
  "notify_on_failure": true
}
```

**Purpose:** Ensure document meets legal and regulatory requirements.

**Validation Display:**
```
COMPLIANCE VALIDATION RESULTS

✅ Required Clauses Present:
   ✓ Governing Law
   ✓ Severability
   ✓ Entire Agreement
   ✓ Termination Provisions

⚠️ Potential Issues:
   ⚠ At-Will Employment clause may not be enforceable in California
   ⚠ Non-compete radius exceeds recommended limit for this jurisdiction

✅ Regulatory Compliance:
   ✓ Complies with FLSA requirements
   ✓ Meets state-specific employment law

Recommendation: Review California-specific employment terms with counsel.

[Acknowledge & Continue] [Request Legal Review]
```

---

## Complete Workflow with HIL Points

```
User Request: "Draft an employment agreement for a Senior Engineer in California"
    ↓
┌─────────────────────────────────────────┐
│ HIL Point 1: Pre-Search Clarification  │  ← OPTIONAL
│ Gather: Position, Salary, Start Date   │
└─────────────────────────────────────────┘
    ↓
Agent searches Google Drive, SharePoint for templates
    ↓
┌─────────────────────────────────────────┐
│ HIL Point 2: Document Selection         │  ← RECOMMENDED
│ Human selects which precedents to use   │
└─────────────────────────────────────────┘
    ↓
Subagent 2: Analyzes selected documents
    ↓
Agent drafts contract using precedent language
    ↓
Subagent 3: Formats draft into proper structure
    ↓
┌─────────────────────────────────────────┐
│ HIL Point 4: Unusual Clause Detection  │  ← AUTOMATIC (if triggered)
│ Flags non-standard non-compete clause  │
└─────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────┐
│ HIL Point 3: Draft Review & Approval   │  ← CRITICAL (ALWAYS REQUIRED)
│ Lawyer reviews full draft              │
└─────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────┐
│ HIL Point 6: Compliance Check          │  ← RECOMMENDED
│ Validates CA employment law compliance │
└─────────────────────────────────────────┘
    ↓
Agent exports draft to PDF
    ↓
┌─────────────────────────────────────────┐
│ HIL Point 5: E-Signature Authorization │  ← REQUIRED (if using DocuSign)
│ Confirm signatories                    │
└─────────────────────────────────────────┘
    ↓
Send via DocuSign (if approved)
    ↓
Final: Contract sent for signature ✅
```

---

## Audit Trail Requirements

For legal compliance, log all HIL interactions:

```json
{
  "agent_execution_id": "exec_abc123",
  "document_type": "employment_agreement",
  "hil_events": [
    {
      "event_id": "hil_001",
      "type": "document_selection",
      "timestamp": "2024-01-15T10:30:00Z",
      "reviewer": "sarah.johnson@company.com",
      "action": "approved",
      "selected_documents": ["doc_123", "doc_456"],
      "duration_seconds": 45
    },
    {
      "event_id": "hil_002",
      "type": "draft_approval",
      "timestamp": "2024-01-15T10:35:00Z",
      "reviewer": "sarah.johnson@company.com",
      "action": "approved_with_edits",
      "edits_made": ["updated_salary_amount", "modified_benefits_clause"],
      "duration_seconds": 320
    },
    {
      "event_id": "hil_003",
      "type": "esignature_authorization",
      "timestamp": "2024-01-15T10:42:00Z",
      "reviewer": "sarah.johnson@company.com",
      "action": "approved",
      "signatories_confirmed": ["john.doe@email.com", "hr@company.com"],
      "duration_seconds": 15
    }
  ],
  "final_status": "sent_for_signature",
  "created_at": "2024-01-15T10:25:00Z",
  "completed_at": "2024-01-15T10:42:30Z"
}
```

---

## Summary

**Total HIL Points:** 6 (2 critical, 2 recommended, 2 optional)

**Critical HIL Points:**
1. ✅ Draft Review & Approval (ALWAYS)
2. ✅ E-Signature Authorization (if sending)

**Recommended HIL Points:**
3. ⚠️ Document Selection Review
4. ⚠️ Compliance Check

**Optional HIL Points:**
5. ℹ️ Pre-Search Clarification
6. ℹ️ Unusual Clause Detection (automatic)

**This ensures legal documents are never finalized without human oversight, maintaining professional responsibility and legal compliance.**
