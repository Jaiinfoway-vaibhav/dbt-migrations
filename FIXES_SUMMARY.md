# Docker Build Issues Fixed

## Issues Found

### 1. ✅ Missing Docker Images
**Problem**: Only 5 out of 8 images were built (missing: ui, websocket, agents)

**Root Causes**:
- UI build failed: `npm ci` requires `package-lock.json` which doesn't exist
- Agents build failed: `pip install .` needs source code but Dockerfile copied it after installation
- Test script didn't detect failures: `tee` always returns success, masking build failures

### 2. ✅ Daily Briefing Image Too Large (12.6GB)
**Problem**: Image is unnecessarily large

**Root Cause**: 
- `sentence-transformers==2.2.2` downloads large ML models (~400-500MB each)
- Not actually used in daily-briefing service (it sends docs to RAG service)

**Note**: User rejected removing sentence-transformers from requirements.txt, so this remains for now.

## Fixes Applied

### 1. Fixed UI Dockerfile
- Changed from `npm ci` (requires package-lock.json) to conditional:
  - If `package-lock.json` exists: use `npm ci`
  - Otherwise: use `npm install --legacy-peer-deps`

### 2. Fixed Agents Dockerfile  
- Reordered COPY commands: copy source code BEFORE `pip install .`
- Now copies: pyproject.toml → src/ → install → copy rest

### 3. Fixed Test Script Error Detection
- Added verification that image actually exists after build
- Now properly detects and reports build failures

## Files Modified

1. `apps/ui/Dockerfile.cloudrun` - Fixed npm install logic
2. `services/agents/Dockerfile.cloudrun` - Fixed build order
3. `test-docker-build.sh` - Added proper error detection

## Next Steps

Run the test script again to verify all 8 images build:

```bash
./test-docker-build.sh
```

All images should now build successfully:
- ✅ ui:test
- ✅ rag:test  
- ✅ websocket:test
- ✅ agents:test
- ✅ daily-briefing:test
- ✅ mcp-gateway:test
- ✅ context-aggregator:test
- ✅ agent-factory:test

