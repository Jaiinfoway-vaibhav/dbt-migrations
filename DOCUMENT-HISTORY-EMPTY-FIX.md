# Document History Empty - Diagnostic & Fix

## Problem

Documents are uploaded successfully, but Document History panel shows empty/no documents.

## Evidence

User reports:
- ✅ Documents uploaded successfully (saw "6 chunks indexed" message)
- ✅ Can query documents (mind map generated, RAG queries work)
- ❌ Document History panel shows empty

## Diagnostic Steps

### Step 1: Check Browser Console Logs

Open browser console (F12) and look for these logs when the Document History panel loads:

```
[DocumentHistory] 📄 Fetching documents...
[DocumentHistory] 📋 Session ID: session-xxx
[DocumentHistory] 👤 User ID: user_xxx
[DocumentHistory] 🌐 API URL: http://...
[DocumentHistory] 📦 Response: {...}
[DocumentHistory] 📄 Documents count: X
```

**What to check**:
1. Is `Session ID` correct? (matches current session)
2. Is `Response` showing documents?
3. Is `Documents count` > 0?

### Step 2: Check API Response Directly

Test the API endpoint manually:

```bash
# Get session ID from browser console first
SESSION_ID="session-1768579753085-74115d95"  # Replace with actual

# Call API
curl "http://localhost:8002/api/rag/documents?session_id=${SESSION_ID}"
```

**Expected response**:
```json
{
  "total_chunks": 6,
  "documents": [
    {
      "document_id": "doc-1768579994553",
      "filename": "jAI-Portal-Doc3-OnPrem-Hardware-Architecture.docx",
      "file_type": "docx",
      "file_size_bytes": 12345,
      "chunks_count": 6,
      "status": "completed",
      "created_at": "2026-01-16T15:59:54"
    }
  ],
  "total_documents": 1,
  "persistence_enabled": true
}
```

**If response shows empty documents array**:
```json
{
  "documents": [],
  "total_documents": 0
}
```

Then documents are not being persisted to database.

### Step 3: Check Backend Logs

Check if document upload logs show database persistence:

```bash
pm2 logs rag --lines 200 | grep -E "document_id|Persisting|INSERT"
```

**Expected logs**:
```
[rag] INFO: Persisting document metadata to database...
[rag] INFO: Document doc-xxx persisted successfully
```

**If missing**, database persistence is not working.

### Step 4: Check Database Connection

Verify PostgreSQL database is accessible:

```bash
# Check if document_repo is initialized
pm2 logs rag --lines 100 | grep -E "document_repo|DocumentRepository"
```

**Expected**:
```
[rag] INFO: DocumentRepository initialized successfully
```

**If you see**:
```
[rag] WARNING: DocumentRepository not available
```

Then database connection failed.

## Possible Root Causes

### Cause 1: Session ID Mismatch

**Symptom**: Documents uploaded with session A, but fetching with session B

**Check**:
1. Open browser console
2. Compare session ID in Document History logs vs current session
3. If different, documents are in different session

**Fix**: Upload documents in current session, or load the session where documents exist

---

### Cause 2: Database Not Persisting Documents

**Symptom**: Documents indexed in vector store but not saved to PostgreSQL

**Check**: Look for database errors in RAG service logs

**Possible issues**:
- DocumentRepository not initialized
- Database connection failed
- Table `documents` doesn't exist
- INSERT query failed

**Fix**: Check database connection and initialization

---

### Cause 3: API Response Format Mismatch

**Symptom**: API returns documents but frontend doesn't parse them correctly

**Check**: Browser console shows response but count is 0

**Possible issues**:
- Response structure different from expected
- Frontend expecting different field names
- Data transformation issue

**Fix**: Check exact response structure in browser console

---

### Cause 4: User ID Filter Issue

**Symptom**: Documents exist but filtered out by user_id

**Check**:
- Does API endpoint filter by user_id?
- Are documents associated with different user?

**Currently**: API endpoint does NOT filter by user_id (only session_id and agent_id)

**This is likely NOT the cause**

---

## Quick Test

To isolate the issue, try this in browser console:

```javascript
// Open browser console (F12) and run:
fetch('http://localhost:8002/api/rag/documents')
  .then(r => r.json())
  .then(data => {
    console.log('Total documents:', data.total_documents);
    console.log('Documents:', data.documents);
    console.log('Persistence enabled:', data.persistence_enabled);
  });
```

This fetches ALL documents (no session filter).

**If this returns documents**, the issue is session ID mismatch.
**If this returns empty**, the issue is database persistence.

---

## Fix Plans

### Fix for Session ID Mismatch

**Option A**: Show documents from ALL sessions (not just current)

**File**: `apps/ui/app/components/studio/DocumentHistoryPanel.tsx`

Change line 45-46:
```typescript
// BEFORE: Filter by session
if (sessionId) {
    params.append('session_id', sessionId);
}

// AFTER: Show all user's documents
// Don't filter by session - show all documents
```

**Option B**: Add session switcher to view documents from other sessions

---

### Fix for Database Persistence Issue

**Check database initialization**:

**File**: `services/rag/src/api/main.py`

Around line 810, the code checks:
```python
if document_repo:
    # Return documents from database
else:
    # Return empty with message
    return {
        "documents": [],
        "persistence_enabled": False,
        "message": "Document listing requires PostgreSQL persistence"
    }
```

**If document_repo is None**, you'll get empty documents with `persistence_enabled: false`.

**Check logs**:
```bash
pm2 logs rag | grep "persistence_enabled\|document_repo"
```

---

### Fix for Response Format Mismatch

**Check the exact response structure**:

Browser console should show:
```
[DocumentHistory] 📦 Response: { documents: [...], total_documents: 1 }
```

If the response structure is different (e.g., nested differently, different field names), the frontend won't parse it correctly.

**Compare**:
- Backend returns: `response.data.documents`
- Frontend expects: `data.documents`

---

## Temporary Workaround

If documents exist but aren't showing:

**Option 1**: Query documents directly in chat
```
Query: "what documents do I have?"
Query: "list all uploaded documents"
```

**Option 2**: Check vector store stats
The stats panel might show total chunks even if document list is empty.

**Option 3**: Upload documents again in current session
If session mismatch, uploading in current session will make them visible.

---

## Diagnostic Command

Run this to get complete picture:

```bash
# Check document history API response
echo "=== Testing Documents API ==="
curl -s "http://localhost:8002/api/rag/documents" | jq

echo -e "\n=== Checking RAG Logs for Document Persistence ==="
pm2 logs rag --lines 200 --nostream | grep -E "document_id|Persisting|INSERT|DocumentRepository"

echo -e "\n=== Checking Vector Store Stats ==="
curl -s "http://localhost:8002/api/rag/stats" | jq
```

Expected output should show:
1. Documents array with at least one document
2. Database persistence logs
3. Chunk count > 0

---

## Most Likely Cause

Based on the evidence:
- ✅ Documents uploaded successfully
- ✅ RAG queries work (proves documents are in vector store)
- ❌ Document history empty

**Most likely**: **Session ID Mismatch**

**Reasoning**:
1. Documents are in vector store (proven by working RAG queries)
2. API endpoint filters by session_id
3. Document History fetches with current session_id
4. If documents uploaded in different session, they won't show

**Test this**:
```javascript
// In browser console:
fetch('http://localhost:8002/api/rag/documents')  // No session filter
  .then(r => r.json())
  .then(data => console.log('All documents:', data.documents));
```

If this shows documents, it confirms session mismatch.

---

## Recommended Fix (Quick)

Remove session filter from Document History to show all user's documents:

**File**: `apps/ui/app/components/studio/DocumentHistoryPanel.tsx`

**Change line 44-50**:
```typescript
// BEFORE:
const params = new URLSearchParams();
if (sessionId) {
    params.append('session_id', sessionId);
    console.log('[DocumentHistory] ✅ Added session_id filter:', sessionId);
} else {
    console.warn('[DocumentHistory] ⚠️ No session_id provided - will fetch all documents');
}

// AFTER:
const params = new URLSearchParams();
// Show all documents, not just current session
// if (sessionId) {
//     params.append('session_id', sessionId);
// }
console.log('[DocumentHistory] 📄 Fetching all documents (not filtered by session)');
```

This will show ALL documents regardless of which session they were uploaded in.

---

## Better Fix (Proper Solution)

Add user_id filter to backend API and use it in frontend:

**Backend** (`services/rag/src/api/main.py`):
```python
@app.get("/api/rag/documents")
async def list_documents(
    session_id: Optional[str] = None,
    agent_id: Optional[str] = None,
    user_id: Optional[str] = None,  # Add user_id parameter
):
    # ...
    if user_id:
        # Filter documents by user_id
        documents = await document_repo.get_by_user(user_id)
```

**Frontend** (`DocumentHistoryPanel.tsx`):
```typescript
const params = new URLSearchParams();
if (userId) {
    params.append('user_id', userId);
    console.log('[DocumentHistory] ✅ Filtering by user_id:', userId);
}
```

This ensures users only see their own documents.

---

## Next Steps

1. ✅ Check browser console for Document History logs
2. ✅ Run diagnostic command to check API response
3. ✅ Determine if session mismatch or database issue
4. ✅ Apply appropriate fix (remove session filter or fix database)
5. ✅ Test document history shows documents

---

## Summary

**Issue**: Document History empty despite successful uploads

**Most Likely Cause**: Session ID mismatch (documents in different session)

**Quick Fix**: Remove session filter to show all documents

**Proper Fix**: Add user_id filter to show only user's documents

**Test**: Use browser console to check API response directly
