# Deployment Fixes Applied

## Issues Found and Fixed

### 1. ✅ UI Health Check Endpoint Missing
**Issue**: UI service Dockerfile referenced `/api/health` but endpoint didn't exist.

**Fix**: Created `apps/ui/app/api/health/route.ts` with proper health check endpoint.

### 2. ✅ UI Service Environment Variables
**Issue**: Deploy script was setting `PYTHONPATH` for all services, including UI (which is Node.js).

**Fix**: Updated `deploy.sh` to handle UI service separately:
- UI service: Sets `PORT` and `HOSTNAME` only
- Python services: Sets `PORT` and `PYTHONPATH`

### 3. ✅ UI Dockerfile Health Check
**Issue**: Alpine Linux doesn't include `wget` by default.

**Fix**: Added `RUN apk add --no-cache wget` to install wget for health checks.

### 4. ✅ Service-Specific Timeouts
**Issue**: All services had same timeout, but WebSocket and RAG need longer timeouts.

**Fix**: Updated deploy script with service-specific timeouts:
- UI: 300s (5 minutes)
- WebSocket: 3600s (1 hour) - for long-lived connections
- RAG: 3600s (1 hour) - for long document processing
- Others: 300s (5 minutes)

### 5. ✅ UI Service Configuration
**Issue**: UI service needs `HOSTNAME` environment variable for Next.js.

**Fix**: Added `HOSTNAME=0.0.0.0` to UI Dockerfile and deploy script.

### 6. ✅ Test Script Health Check
**Issue**: Test script didn't account for UI using `/api/health` vs others using `/health`.

**Fix**: Updated test script to check correct health endpoint based on service type.

## Verification Checklist

- ✅ All services have health check endpoints
- ✅ UI service has `/api/health` route
- ✅ Deploy script handles UI vs Python services correctly
- ✅ Service-specific timeouts configured
- ✅ Dockerfiles use PORT environment variable
- ✅ Health checks work in Dockerfiles
- ✅ Test script checks correct endpoints

## Files Modified

1. `apps/ui/app/api/health/route.ts` - Created health check endpoint
2. `apps/ui/Dockerfile.cloudrun` - Added wget, HOSTNAME env var
3. `deploy.sh` - Service-specific deployment configuration
4. `test-docker-build.sh` - Fixed health check endpoint detection

## Ready for Deployment

All issues have been fixed. The deployment is now ready:

```bash
# Test locally first
./test-docker-build.sh

# Deploy to Cloud Run
export GCP_PROJECT_ID=your-project-id
export GCP_REGION=us-central1
./deploy.sh
```
