# Entity Extraction Fix Deployment Guide

## Changes Made

### 1. **Fixed Orphaned Reference Bug**
- Removed `_fallback_client` reference that was causing crashes after OpenAI fallback removal

### 2. **Improved Prompting**
- Split into separate system and user prompts
- System prompt now properly enforced for Claude via OpenRouter
- Clearer JSON format instructions
- Removed ambiguous examples that confused the model

### 3. **Enhanced JSON Parsing**
- New `_clean_json_string()` method for robust JSON extraction
- Handles markdown code blocks, leading text, trailing text
- Finds matching braces automatically
- Validates JSON structure before parsing

### 4. **Better Error Handling**
- Comprehensive logging at every step
- Shows exactly what Claude returns
- Attempts recovery with single-quote to double-quote conversion
- Graceful degradation to empty results instead of crashes

### 5. **Refactored Code Structure**
- Separated JSON parsing from entity extraction (`_extract_entities_from_data`)
- Cleaner error recovery flow
- Better code reusability

## Files to Deploy

1. **services/rag/src/graph_store/entity_extractor.py** - Main fix

## Deployment Steps

### Step 1: Backup Current File
```bash
ssh jipl@35.209.138.158
cd /home/jipl/IntelliBooksStudio
cp services/rag/src/graph_store/entity_extractor.py services/rag/src/graph_store/entity_extractor.py.backup.$(date +%Y%m%d_%H%M%S)
```

### Step 2: Copy Fixed File from Local Machine

**On your local Windows machine:**
```bash
# Navigate to the project directory
cd c:\Users\JIPL\Desktop\audio-transcription

# Copy the file to server (you'll need to set up SSH keys or use password)
scp services/rag/src/graph_store/entity_extractor.py jipl@35.209.138.158:/home/jipl/IntelliBooksStudio/services/rag/src/graph_store/
```

**OR manually copy the file using WinSCP/FileZilla/any SFTP client**

### Step 3: Restart Backend Service
```bash
ssh jipl@35.209.138.158
cd /home/jipl/IntelliBooksStudio
pm2 restart backend
```

### Step 4: Monitor Logs
```bash
# Watch logs in real-time
pm2 logs backend --lines 100

# Look for these success indicators:
# ✅ "Using entity extraction with model=..."
# ✅ "LLM response from anthropic/claude-sonnet-4 (first 300 chars): ..."
# ✅ "JSON parsed successfully"
# ✅ "Extracted X entities and Y relationships"
```

## Testing

### Test 1: Upload a Document
1. Go to http://35.209.138.158/
2. Upload a test document (PDF, TXT, or DOCX)
3. Check PM2 logs for entity extraction success messages

### Test 2: Chat with Mind Map Node
1. Generate a mind map from uploaded document
2. Click on a node in the mind map
3. Try chatting with the node
4. Should work without JSON parsing errors

## What to Look For

### Success Indicators:
- ✅ No "Failed to parse extraction result as JSON" errors
- ✅ Logs show "JSON parsed successfully"
- ✅ Entities and relationships extracted (count > 0)
- ✅ Mind map node chat works
- ✅ Neo4j graph gets populated with entities

### If Still Failing:
1. Check if OpenRouter API key is set: `echo $OPENROUTER_API_KEY`
2. Verify the model name is correct in settings
3. Look for the detailed error logs added by this fix
4. Share the full PM2 log output showing:
   - "Model raw response (attempt 1): ..."
   - "Parsing JSON, initial length: ..."
   - Any error messages

## Rollback (If Needed)

```bash
ssh jipl@35.209.138.158
cd /home/jipl/IntelliBooksStudio/services/rag/src/graph_store
cp entity_extractor.py.backup.* entity_extractor.py
pm2 restart backend
```

## Key Improvements

1. **System Messages Work Now**: Claude via OpenRouter now gets proper system instructions
2. **Robust JSON Extraction**: Handles various response formats (markdown, plain text, etc.)
3. **Better Debugging**: Detailed logs show exactly what's happening
4. **Graceful Failures**: Returns empty results instead of crashing
5. **Recovery Attempts**: Tries multiple cleanup strategies before giving up
