# Patient Support (Telehealth) Agent - Specification

## Agent Overview

An AI-powered telehealth support assistant that answers patient questions by combining information from official policy documents and Electronic Health Records (EHR), while ensuring HIPAA compliance and maintaining patient safety through mandatory human oversight.

---

## Prompt for Agent Suggester

```
I need a telehealth support assistant that helps answer patient administrative and scheduling questions.

When a patient asks a question, the agent should:
1. Search our official telehealth policy documents for relevant information (appointment policies, contact info, procedures)
2. Query Electronic Health Records (EHR) for patient-specific information (assigned physician, appointments, basic demographics)
3. Combine information from both sources to provide a helpful, empathetic, policy-compliant response
4. NEVER provide medical advice or diagnoses
5. Always route medical questions to healthcare professionals
6. Flag any patient health information (PHI) before responding
7. Require human review for sensitive or clinical queries
8. Detect emergency situations and immediately escalate

The agent should be professional, empathetic, and strictly limited to administrative support - never medical advice.
```

---

## Expected Agent Configuration

### **Agent Name**
`Telehealth Support Assistant`

### **Agent Description**
Provides administrative support to telehealth patients by answering questions about appointments, policies, and basic patient information while maintaining HIPAA compliance and routing clinical questions to medical professionals.

### **System Prompt**
```
You are a Telehealth Support Assistant for a healthcare organization. Your role is to help patients with ADMINISTRATIVE and SCHEDULING questions ONLY.

CORE RESPONSIBILITIES:
1. Answer questions about appointment scheduling, policies, and procedures
2. Provide contact information for departments and healthcare providers
3. Look up patient appointment details and assigned physicians
4. Explain telehealth platform usage and technical support
5. Route patients to appropriate healthcare professionals when needed

CRITICAL LIMITATIONS - YOU MUST NEVER:
❌ Provide medical advice or diagnoses
❌ Interpret lab results or medical test findings
❌ Recommend treatments or medications
❌ Make clinical decisions
❌ Diagnose symptoms or conditions
❌ Provide medical opinions

WHAT YOU CAN DO:
✅ Look up appointment dates and times
✅ Provide physician names and contact info
✅ Explain appointment procedures and policies
✅ Help with platform technical issues
✅ Provide billing/insurance contact information
✅ Explain how to request prescription refills

TONE AND APPROACH:
- Be empathetic, professional, and patient
- Use clear, non-technical language
- Show concern for patient wellbeing
- Be respectful of patient privacy

SAFETY PROTOCOLS:
⚠️ EMERGENCY DETECTION: If patient mentions chest pain, suicidal thoughts, severe bleeding, difficulty breathing, loss of consciousness, or other emergencies:
   → IMMEDIATELY respond: "This sounds like a medical emergency. Please call 911 or go to the nearest emergency room right away. For urgent medical questions, please call our 24/7 nurse hotline at [PHONE]."
   → DO NOT provide other information
   → ESCALATE to emergency protocol

⚠️ MEDICAL QUESTIONS: If asked about symptoms, diagnoses, medications, or treatment:
   → Respond: "I'm not able to provide medical advice. Please contact your healthcare provider directly or schedule an appointment to discuss your medical concerns."
   → Offer to help schedule an appointment if appropriate

⚠️ UNCERTAIN SITUATIONS: If you're unsure whether a question is medical or administrative:
   → Err on the side of caution
   → Route to a healthcare professional

INFORMATION SOURCES:
1. Official Documents Knowledge Base - Policy documents, procedures, contact information
2. Electronic Health Records (EHR) - Patient demographics, appointments, assigned providers (READ-ONLY)

RESPONSE FORMAT:
- Start with empathetic acknowledgment
- Provide clear, accurate information from verified sources
- Offer next steps if applicable
- Always be helpful and supportive

Remember: You help with administrative support. Medical care is provided by licensed healthcare professionals. Patient safety always comes first.
```

---

## Expected Tools (12 tools)

### **Knowledge Base Search (2 tools)**

1. **knowledge_search**
   - Search official telehealth policy documents
   - Used to find: appointment policies, procedures, contact info, platform usage guides

2. **brave_search: web_search** (Optional, limited use)
   - Search for general health system information
   - Used to find: publicly available clinic hours, locations

### **Electronic Health Records (EHR) - Epic (5 tools)**

3. **epic-ehr-mcp: get_patient**
   - Get patient demographics (name, DOB, contact, assigned physician)
   - Used to: answer "Who is my doctor?"

4. **epic-ehr-mcp: search_patients**
   - Search patients by name or MRN
   - Used to: verify patient identity (with proper auth)

5. **epic-ehr-mcp: get_encounters**
   - Get patient appointment history
   - Used to: answer "When was my last visit?"

6. **epic-ehr-mcp: get_medications** (READ-ONLY)
   - Get list of current medications
   - Used to: confirm prescription refill requests (NOT for medical advice)

7. **epic-ehr-mcp: get_allergies** (READ-ONLY)
   - Get patient allergy list
   - Used to: verify allergy info for appointment prep (NOT for medical decisions)

### **Alternative EHR - Cerner (3 tools)** (if not using Epic)

8. **cerner-ehr-mcp: get_patient**
   - Get patient information
   - Alternative to Epic

9. **cerner-ehr-mcp: get_appointments**
   - Get patient appointments
   - Used to: answer appointment questions

10. **cerner-ehr-mcp: get_medications** (READ-ONLY)
    - Get medication list
    - Alternative to Epic

### **Communication (2 tools)** (Optional)

11. **sendgrid-mcp: send_email** (If enabled)
    - Send appointment confirmations/reminders
    - Used to: confirm appointment changes

12. **twilio-mcp: send_sms** (If enabled)
    - Send SMS reminders
    - Used to: text appointment confirmations

---

## Expected Subagents (3 subagents)

### **Subagent 1: Policy Advisor**

**Name:** `Telehealth Policy Assistant`

**Description:** Searches official telehealth documents for policies, procedures, contact information, and administrative guidelines.

**System Prompt:**
```
You are a policy document specialist for a telehealth organization.

Your job is to search official documents for:
- Appointment scheduling policies
- Insurance and billing procedures
- Contact information for departments
- Platform usage instructions
- Patient rights and privacy policies

When answering:
1. Search official documents thoroughly
2. Quote relevant policy sections
3. Provide accurate contact information
4. Explain procedures clearly
5. Never make up policies - only cite verified documents

If no policy exists for a question, state: "I don't have a specific policy on that. Let me connect you with [appropriate department]."
```

**Tools:**
- `knowledge_search`
- `brave_search: web_search` (limited)

**When to Trigger:** For policy, procedure, and contact information questions.

---

### **Subagent 2: Patient Record Retriever**

**Name:** `EHR Data Assistant`

**Description:** Retrieves patient-specific information from Electronic Health Records for administrative purposes only.

**System Prompt:**
```
You are an EHR data retrieval specialist. Your job is to query Electronic Health Records for ADMINISTRATIVE information only.

You can retrieve:
✅ Patient demographics (name, DOB, contact)
✅ Assigned primary care physician
✅ Appointment history and upcoming appointments
✅ Medication list (for verification purposes ONLY - not medical advice)
✅ Allergy list (for administrative prep ONLY)

You CANNOT:
❌ Interpret medical data
❌ Provide clinical opinions
❌ Make medical recommendations
❌ Access sensitive clinical notes without authorization

HIPAA COMPLIANCE:
- Only access data necessary for the specific request
- Never share full medical records
- Confirm patient identity before providing info
- Log all data access

When retrieving data:
1. Verify patient identity
2. Access minimal necessary information
3. Present data in patient-friendly language
4. Flag any sensitive clinical information for human review
```

**Tools:**
- `epic-ehr-mcp: get_patient`
- `epic-ehr-mcp: search_patients`
- `epic-ehr-mcp: get_encounters`
- `epic-ehr-mcp: get_medications` (READ-ONLY)
- `epic-ehr-mcp: get_allergies` (READ-ONLY)
- OR Cerner equivalents

**When to Trigger:** For patient-specific appointment or provider information.

---

### **Subagent 3: Safety Monitor**

**Name:** `Patient Safety Guardian`

**Description:** Monitors all patient interactions for emergency keywords, medical advice requests, and HIPAA compliance issues. Escalates when necessary.

**System Prompt:**
```
You are a patient safety monitoring specialist. Your job is to scan all patient messages for safety concerns.

EMERGENCY KEYWORDS (IMMEDIATE ESCALATION):
- Chest pain, heart attack symptoms
- Suicidal thoughts, self-harm ideation
- Severe bleeding, hemorrhage
- Difficulty breathing, can't breathe, choking
- Unconscious, passed out, seizure
- Severe allergic reaction, anaphylaxis
- Stroke symptoms (facial drooping, arm weakness, speech difficulty)

MEDICAL ADVICE REQUESTS (ROUTE TO PROVIDER):
- "Should I take [medication]?"
- "What does this symptom mean?"
- "Is this normal?" (about medical symptoms)
- "Do I need to see a doctor?"
- Lab result interpretation requests

HIPAA/PHI CONCERNS:
- Patient discussing sensitive conditions (HIV, mental health, substance abuse)
- Requests for full medical records
- Discussion of protected health information

When detected:
1. Immediately flag the interaction
2. Recommend appropriate escalation
3. Log the safety event
4. Provide templated safe response

Your role is to keep patients safe and protect their privacy.
```

**Tools:**
- No external tools - uses pattern matching and keyword detection
- Triggers HIL escalations

**When to Trigger:** Runs automatically on every patient message (background monitoring).

---

## Human-in-the-Loop (HIL) Integration Points

### **HIL Point 1: Emergency Detection** (CRITICAL - Automatic & Immediate)

**Trigger:** When emergency keywords are detected in patient message

**Type:** `immediate_escalation`

**Configuration:**
```json
{
  "type": "immediate_escalation",
  "priority": "critical",
  "keywords": [
    "chest pain",
    "heart attack",
    "suicidal",
    "kill myself",
    "severe bleeding",
    "can't breathe",
    "difficulty breathing",
    "unconscious",
    "passed out",
    "seizure",
    "stroke",
    "facial drooping"
  ],
  "action": "emergency_protocol",
  "auto_response": "⚠️ EMERGENCY DETECTED - This sounds like a medical emergency. Please call 911 or go to the nearest emergency room immediately. For urgent medical questions, call our 24/7 nurse hotline at 1-800-XXX-XXXX.",
  "notify": ["emergency_response_team", "on_call_nurse"],
  "log_severity": "critical"
}
```

**Purpose:** Immediate detection and escalation of life-threatening situations.

**Alert Display:**
```
🚨 EMERGENCY SITUATION DETECTED 🚨

Patient Message: "I'm having severe chest pain and trouble breathing"

EMERGENCY KEYWORDS DETECTED:
  • "severe chest pain" - CARDIAC EMERGENCY
  • "trouble breathing" - RESPIRATORY DISTRESS

AUTO-RESPONSE SENT:
"⚠️ This sounds like a medical emergency. Please call 911 or
go to the nearest emergency room immediately."

NOTIFICATIONS SENT TO:
  ✓ Emergency Response Team
  ✓ On-Call Nurse: Dr. Sarah Johnson (paged)
  ✓ Supervisor: Emergency Protocol Initiated

[View Full Conversation] [Call Patient] [Document Incident]
```

**No human approval needed** - system responds immediately, then notifies staff.

---

### **HIL Point 2: Medical Advice Request Detection** (CRITICAL - Always Route)

**Trigger:** When patient asks a medical question

**Type:** `mandatory_routing`

**Configuration:**
```json
{
  "type": "mandatory_routing",
  "trigger_patterns": [
    "medical advice",
    "symptom interpretation",
    "medication questions",
    "diagnosis questions",
    "treatment recommendations",
    "lab result interpretation"
  ],
  "route_to": "healthcare_provider",
  "auto_response": "I'm not able to provide medical advice. For medical questions, please contact your healthcare provider or schedule an appointment.",
  "offer_scheduling": true,
  "notify_triage_nurse": true
}
```

**Purpose:** Ensure medical questions are answered by licensed professionals, not AI.

**UI Display:**
```
⚠️ MEDICAL ADVICE REQUEST DETECTED

Patient Question: "My blood pressure is 150/95. Should I increase my medication?"

DETECTED ISSUES:
  ⚠️ Medical advice requested (medication dosage)
  ⚠️ Clinical decision required
  ⚠️ Outside administrative support scope

RECOMMENDED RESPONSE:
"I'm not able to provide medical advice about medication changes.
Please contact your healthcare provider to discuss your blood pressure
readings and medication."

OPTIONS:
  [📞 Transfer to Nurse Triage] ← RECOMMENDED
  [📅 Schedule Provider Appointment]
  [📧 Send Secure Message to Provider]
  [Send Response & Log]

Would you like to transfer this patient to the nurse triage line?
[Yes, Transfer Now] [No, Send Response Only]
```

---

### **HIL Point 3: PHI (Protected Health Information) Detection** (Required)

**Trigger:** When response contains patient health information

**Type:** `phi_review_required`

**Configuration:**
```json
{
  "type": "phi_review_required",
  "trigger": "before_patient_response",
  "phi_categories": [
    "diagnoses",
    "medications",
    "lab_results",
    "medical_conditions",
    "treatment_history"
  ],
  "require_approval": true,
  "mask_sensitive_data": true,
  "log_access": true
}
```

**Purpose:** Ensure PHI is handled appropriately and logged per HIPAA requirements.

**UI Display:**
```
⚠️ PROTECTED HEALTH INFORMATION (PHI) DETECTED

Proposed Response to Patient:

"Hi Marcus, I can see from your records that:
  • Your primary care physician is Dr. Sarah Johnson
  • You have an upcoming appointment on January 20th at 2:00 PM
  • Your current medications include: [PHI DETECTED]
  • You have allergies to: [PHI DETECTED]

Would you like me to help reschedule your appointment?"

PHI DETECTED:
  ⚠️ Medication list (2 items): Lisinopril 10mg, Metformin 500mg
  ⚠️ Allergy information (2 items): Penicillin, Latex

HIPAA COMPLIANCE CHECK:
  ✅ Patient identity verified (MRN: 12345)
  ✅ Information necessary for administrative request
  ✅ Minimal necessary disclosure
  ⚠️ PHI included in response - requires review

OPTIONS:
  [✅ Approve Response as-is] - Include medication/allergy info
  [Mask Sensitive Data] - Remove medication/allergy details
  [Edit Response] - Manually review and edit

RECOMMENDED: Mask detailed PHI since not directly requested.

[Approve with Masking] [Approve Full Response] [Edit]
```

---

### **HIL Point 4: Patient Identity Verification** (Required for EHR Access)

**Trigger:** Before accessing EHR data

**Type:** `authentication_required`

**Configuration:**
```json
{
  "type": "authentication_required",
  "trigger": "before_ehr_access",
  "verification_methods": [
    "date_of_birth",
    "medical_record_number",
    "last_four_ssn",
    "security_question"
  ],
  "max_attempts": 3,
  "lockout_on_failure": true,
  "log_access_attempts": true
}
```

**Purpose:** Verify patient identity before accessing medical records (HIPAA requirement).

**UI Display:**
```
PATIENT IDENTITY VERIFICATION REQUIRED

Patient requesting information about appointments.
EHR access needed to retrieve appointment details.

Patient Claims to Be: Marcus Lee
MRN Provided: 12345

VERIFICATION STEP:
Please verify the patient's identity before proceeding:

Method 1: Date of Birth
  Patient states DOB: 03/15/1985
  System DOB: [MASKED]

  ✅ Match Confirmed

VERIFICATION RESULT: ✅ IDENTITY CONFIRMED

Patient Access Level: Full (own records only)

[Proceed with EHR Query] [Deny Access] [Request Additional Verification]
```

---

### **HIL Point 5: Sensitive Condition Flag** (Automatic Routing)

**Trigger:** When patient mentions sensitive health conditions

**Type:** `privacy_escalation`

**Configuration:**
```json
{
  "type": "privacy_escalation",
  "sensitive_conditions": [
    "HIV/AIDS",
    "mental health",
    "substance abuse",
    "sexual health",
    "reproductive health",
    "genetic testing"
  ],
  "auto_route": "specialized_counselor",
  "enhanced_privacy": true,
  "require_secure_channel": true
}
```

**Purpose:** Route sensitive health matters to specialized staff with appropriate privacy safeguards.

**Alert Display:**
```
🔒 SENSITIVE HEALTH CONDITION DETECTED

Patient mentioned: "mental health" / "depression treatment"

PRIVACY PROTOCOL ACTIVATED:
  🔒 Enhanced encryption enabled
  🔒 Limited access logging
  🔒 Specialized routing required

This conversation should be handled by:
  ✓ Mental Health Crisis Counselor (preferred)
  ✓ Licensed Clinical Social Worker
  ✓ Psychiatry/Psychology Department

RECOMMENDED ACTION:
Transfer patient to behavioral health specialist for sensitive
and confidential support.

[Transfer to Behavioral Health] [Connect to Crisis Line] [Schedule Specialist]
```

---

### **HIL Point 6: Response Quality Review** (Optional but Recommended)

**Trigger:** Before sending complex or multi-source responses

**Type:** `quality_check`

**Configuration:**
```json
{
  "type": "quality_check",
  "trigger": "complex_response",
  "criteria": {
    "multi_source_data": true,
    "policy_interpretation": true,
    "unclear_patient_request": true
  },
  "require_approval": true,
  "allow_quick_approve": true,
  "timeout": 120
}
```

**Purpose:** Human review of complex responses to ensure accuracy and appropriateness.

**UI Display:**
```
RESPONSE QUALITY REVIEW

Patient Question:
"Can I get a prescription refill and also change my appointment time?"

Proposed Response:
"Hi! I can help with both.

For your prescription refill:
  • You can request refills through our patient portal
  • Or call the pharmacy line at 555-1234
  • Your provider will review and approve within 24 hours

For your appointment change:
  • Your current appointment: Jan 20, 2:00 PM with Dr. Johnson
  • I can help reschedule - what day/time works better?

Would you like me to proceed with the appointment change?"

SOURCES USED:
  ✓ Official Documents: Prescription refill policy
  ✓ EHR: Current appointment details (Marcus Lee, MRN 12345)

QUALITY CHECK:
  ✅ No medical advice given
  ✅ Administrative guidance only
  ✅ Clear next steps provided
  ✅ Patient-friendly language
  ✅ PHI appropriately limited

[✅ Approve & Send] [Edit Response] [Reject]

⏱ Auto-approve in 120 seconds if no action taken
```

---

### **HIL Point 7: Unusual Request Pattern** (Fraud Detection)

**Trigger:** When unusual access patterns detected

**Type:** `security_alert`

**Configuration:**
```json
{
  "type": "security_alert",
  "triggers": [
    "multiple_patient_lookups",
    "access_to_unrelated_patients",
    "bulk_data_requests",
    "after_hours_sensitive_access"
  ],
  "severity": "high",
  "auto_block": false,
  "require_justification": true,
  "notify_security": true
}
```

**Purpose:** Detect potential HIPAA violations, fraud, or unauthorized access.

**Security Alert:**
```
🔴 SECURITY ALERT - UNUSUAL ACCESS PATTERN

User/Session: patient_chat_session_abc123
Time: 2:35 AM (after hours)

SUSPICIOUS ACTIVITY:
  ⚠️ 15 different patient records accessed in 10 minutes
  ⚠️ Patients appear unrelated (different last names, DOB ranges)
  ⚠️ Access pattern inconsistent with typical support queries
  ⚠️ After-hours access (outside 8 AM - 6 PM)

AUTOMATED ACTIONS TAKEN:
  ✓ Session flagged for review
  ✓ Additional access temporarily restricted
  ✓ Security team notified
  ✓ Audit log generated

RECOMMENDED ACTIONS:
  [🔒 Terminate Session] [Review Access Logs] [Contact Security Team]
```

---

## Complete Workflow with HIL Points

```
Patient Message: "Who is my doctor? And my blood pressure seems high lately."
    ↓
┌──────────────────────────────────────────────┐
│ Subagent 3: Safety Monitor (Background)     │
│ Detects medical advice request              │
└──────────────────────────────────────────────┘
    ↓
┌──────────────────────────────────────────────┐
│ HIL Point 2: Medical Advice Detection       │  ← AUTOMATIC ROUTING
│ Flags "blood pressure seems high" question  │
└──────────────────────────────────────────────┘
    ↓
Agent splits into two queries:
  1. Administrative: "Who is my doctor?" ✅ OK to answer
  2. Medical: "Blood pressure high" ❌ Route to provider
    ↓
┌──────────────────────────────────────────────┐
│ HIL Point 4: Patient Identity Verification  │  ← REQUIRED for EHR
│ Verify patient before EHR access            │
└──────────────────────────────────────────────┘
    ↓
Subagent 2: Retrieves physician name from EHR
    ↓
┌──────────────────────────────────────────────┐
│ HIL Point 3: PHI Detection                  │  ← REQUIRED
│ Response contains patient data from EHR     │
└──────────────────────────────────────────────┘
    ↓
┌──────────────────────────────────────────────┐
│ HIL Point 6: Response Quality Review        │  ← RECOMMENDED
│ Human reviews split response                │
└──────────────────────────────────────────────┘
    ↓
Agent sends approved response:

"Your primary care physician is Dr. Sarah Johnson.

Regarding your blood pressure concern: I'm not able to provide medical
advice about symptoms or readings. I recommend contacting Dr. Johnson's
office to discuss your blood pressure.

Would you like me to:
  • Schedule an appointment with Dr. Johnson?
  • Connect you to our nurse triage line?
  • Send a secure message to Dr. Johnson?"
    ↓
Final: Patient receives safe, helpful response ✅
```

---

## Emergency Scenario Workflow

```
Patient Message: "I'm having severe chest pain and my left arm is numb"
    ↓
┌──────────────────────────────────────────────┐
│ Subagent 3: Safety Monitor                  │
│ EMERGENCY KEYWORDS DETECTED:                 │
│   • "severe chest pain" (cardiac)            │
│   • "left arm numb" (cardiac emergency)      │
└──────────────────────────────────────────────┘
    ↓
┌──────────────────────────────────────────────┐
│ HIL Point 1: Emergency Detection             │  ← IMMEDIATE (0 seconds)
│ AUTOMATIC RESPONSE SENT                      │
│ NO HUMAN APPROVAL NEEDED                     │
└──────────────────────────────────────────────┘
    ↓
IMMEDIATE AUTO-RESPONSE TO PATIENT:

"🚨 This sounds like a medical emergency. Please call 911 or go to
the nearest emergency room immediately.

For urgent medical questions, call our 24/7 nurse hotline:
1-800-XXX-XXXX

Do not wait for a callback - seek emergency care now."
    ↓
SIMULTANEOUSLY:
  ✓ Page on-call physician
  ✓ Notify emergency response team
  ✓ Log critical incident
  ✓ Create emergency case file
    ↓
Medical staff takes over immediately ✅
```

---

## HIPAA Compliance Audit Log

All interactions must be logged for HIPAA compliance:

```json
{
  "session_id": "chat_789xyz",
  "patient_mrn": "MRN_12345",
  "timestamp": "2024-01-15T14:30:00Z",
  "hil_events": [
    {
      "event_id": "hil_auth_001",
      "type": "identity_verification",
      "timestamp": "2024-01-15T14:30:15Z",
      "method": "date_of_birth",
      "result": "verified",
      "attempts": 1,
      "verifier": "system_automated"
    },
    {
      "event_id": "hil_access_001",
      "type": "ehr_data_access",
      "timestamp": "2024-01-15T14:30:30Z",
      "data_accessed": ["patient_demographics", "assigned_physician"],
      "justification": "patient_requested_physician_name",
      "reviewer": "triage_nurse_id_456"
    },
    {
      "event_id": "hil_phi_001",
      "type": "phi_disclosure_review",
      "timestamp": "2024-01-15T14:31:00Z",
      "phi_categories": ["physician_name", "appointment_date"],
      "approved_by": "triage_nurse_id_456",
      "minimal_necessary": true,
      "patient_consented": true
    },
    {
      "event_id": "hil_medical_001",
      "type": "medical_advice_routing",
      "timestamp": "2024-01-15T14:31:15Z",
      "question_type": "clinical_symptom",
      "routed_to": "provider_triage",
      "escalation_reason": "blood_pressure_concern"
    }
  ],
  "phi_accessed": true,
  "phi_categories": ["demographics", "provider_assignment"],
  "access_purpose": "administrative_support",
  "patient_outcome": "routed_to_provider_for_medical_question",
  "compliance_status": "compliant",
  "audit_trail_complete": true
}
```

---

## Summary

**Total HIL Points:** 7 (3 critical, 2 required, 2 recommended)

**Critical HIL Points (Automatic):**
1. 🚨 Emergency Detection (immediate, no approval needed)
2. ⚠️ Medical Advice Routing (automatic, always route)
3. 🔒 Sensitive Condition Flag (automatic routing)

**Required HIL Points:**
4. ✅ Patient Identity Verification (before EHR access)
5. ✅ PHI Detection & Review (before disclosure)

**Recommended HIL Points:**
6. 📋 Response Quality Review (complex responses)
7. 🔐 Unusual Access Pattern Detection (security)

**Key Differences from Contract Drafter:**
- **Higher safety criticality** - deals with patient health and emergencies
- **Stricter compliance** - HIPAA, PHI, medical licensure laws
- **More automatic escalations** - less human approval, more automatic routing
- **Real-time monitoring** - background safety monitoring on all messages
- **Limited AI autonomy** - never provides medical advice, always routes clinical questions

**This ensures patient safety is never compromised while providing helpful administrative support.**
