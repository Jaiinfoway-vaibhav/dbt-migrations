# PostgreSQL Connection Issue - RESOLVED ✅

## Problem Summary

The daily-briefing (8008) and agents (8001) services were failing to start with the error:
```
asyncpg.exceptions.InvalidPasswordError: password authentication failed for user "admin"
```

## Root Cause

**There were TWO PostgreSQL instances running on port 5432:**
1. **Local PostgreSQL** (Windows native installation) - PID 26248
2. **Docker PostgreSQL** (container) - PID 24880

When services tried to connect to `localhost:5432`, they were connecting to the **local PostgreSQL** instance which had a different password, NOT the Docker container.

## Solution

Changed Docker PostgreSQL to use **port 5433** instead of 5432 to avoid the conflict.

### Changes Made

1. **Updated `infrastructure/docker/docker-compose.override.yml`:**
   ```yaml
   services:
     postgres:
       ports:
         - "5433:5432"  # Expose PostgreSQL on 5433 (host) -> 5432 (container)
   ```

2. **Updated `.env` (root):**
   ```bash
   DATABASE_URL=postgresql://admin:devpassword123@localhost:5433/intellibooks
   POSTGRES_PORT=5433
   ```

3. **Updated service-specific `.env` files:**
   - `services/daily-briefing/.env`
   - `services/websocket/.env`

   Changed `POSTGRES_PORT=5432` to `POSTGRES_PORT=5433`

4. **Fixed Pydantic Configuration** (services/agents and services/daily-briefing):
   - Changed from using `os.getenv()` to proper Pydantic `model_config` with absolute `.env` file paths
   - This ensures environment variables are loaded correctly from `.env` files

## Verification

✅ **asyncpg connection test passed:**
```bash
python -c "import asyncio; import asyncpg; asyncio.run(asyncpg.connect('postgresql://admin:devpassword123@localhost:5433/intellibooks')); print('SUCCESS')"
# Output: SUCCESS - asyncpg connection works
```

✅ **Daily-briefing service startup:**
```
INFO - Connected to PostgreSQL
```

## For Production Deployment (Google Cloud Run)

In Google Cloud Run, this port conflict won't exist because:
- Cloud SQL will be accessed via Unix socket (`/cloudsql/PROJECT:REGION:INSTANCE`)
- Or via private IP in VPC (no localhost conflicts)
- No local PostgreSQL installation on Cloud Run containers

The deployment plan already accounts for this - see [DEPLOYMENT_PLAN.md](DEPLOYMENT_PLAN.md).

## Next Steps

1. ✅ PostgreSQL is now running correctly on port 5433
2. ✅ All services configured to use port 5433
3. ⚠️ Need to install missing Python packages (neo4j, etc.)
4. 🚀 Ready to proceed with Cloud Run deployment planning

---

**Fixed by**: Identifying port conflict between local and Docker PostgreSQL
**Date**: January 6, 2026
**Status**: RESOLVED ✅
