# IntelliBooks Studio - Coolify Deployment Guide

Complete guide to deploy IntelliBooks Studio on GCP VM using Coolify.

## Prerequisites

- GCP VM with Coolify installed and accessible
- Access to Coolify dashboard at `http://VM_EXTERNAL_IP:8000`
- Git repository URL (or ability to upload files)

## Step 1: Access Coolify Dashboard

1. Open browser: `http://YOUR_VM_EXTERNAL_IP:8000`
2. Login with your admin credentials
3. Ensure your server is detected and running

## Step 2: Create New Resource - Docker Compose

1. Click **"New Resource"** → **"Docker Compose"**
2. Fill in the details:
   - **Name**: `intellibooks-studio`
   - **Description**: `IntelliBooks Studio - AI-Powered Document Intelligence Platform`
   - **Server**: Select your VM server

## Step 3: Configure Source

### Option A: Git Repository (Recommended)

1. **Source Type**: Select "Git Repository"
2. **Repository URL**: Your Git repository URL
3. **Branch**: `main` or `master`
4. **Docker Compose File Path**: `infrastructure/docker/docker-compose.yml`
5. **Dockerfile Path**: `Dockerfile` (for app-services if adding separately)

### Option B: Upload Files

1. **Source Type**: Select "Local"
2. Upload `infrastructure/docker/docker-compose.yml`
3. Upload `Dockerfile` (if using standalone container)

## Step 4: Add Environment Variables

Go to your resource → **"Environment Variables"** → **"Add Variable"**

### Infrastructure Variables

Add these first (they're used by docker-compose.yml):

```
DB_PASSWORD=your-secure-postgres-password
RABBITMQ_PASSWORD=your-secure-rabbitmq-password
NEO4J_USER=neo4j
NEO4J_PASSWORD=your-secure-neo4j-password
```

### Application Service Variables

```
# LLM Providers
OPENAI_API_KEY=sk-your-openai-key
ANTHROPIC_API_KEY=sk-ant-your-anthropic-key
OPENROUTER_API_KEY=sk-or-your-openrouter-key
DEFAULT_LLM_PROVIDER=openrouter
OPENROUTER_MODEL=anthropic/claude-sonnet-4

# Authentication
CLERK_SECRET_KEY=sk_live_your-clerk-secret-key
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_live_your-clerk-publishable-key

# OAuth Integration
NEXT_PUBLIC_NANGO_PUBLIC_KEY=your-nango-public-key
NANGO_SECRET_KEY=your-nango-secret-key
NANGO_API_URL=https://api.nango.dev

# Service URLs (Update with your VM IP)
NEXT_PUBLIC_WS_URL=ws://YOUR_VM_IP:8004
NEXT_PUBLIC_RAG_URL=http://YOUR_VM_IP:8002

# Database Connection (for services)
DATABASE_URL=postgresql://admin:${DB_PASSWORD}@postgres:5432/intellibooks
REDIS_URL=redis://redis:6379

# Qdrant
QDRANT_HOST=qdrant
QDRANT_PORT=6333

# Neo4j
NEO4J_URI=bolt://neo4j:7687
NEO4J_USER=${NEO4J_USER}
NEO4J_PASSWORD=${NEO4J_PASSWORD}

# Python Path
PYTHONPATH=/app

# Service Ports
PORT=8002
```

### Using Coolify Secrets (Recommended for Sensitive Data)

For sensitive values, use Coolify's Secrets feature:

1. Go to **"Secrets"** → **"Add Secret"**
2. Create secrets for:
   - `DB_PASSWORD`
   - `OPENAI_API_KEY`
   - `ANTHROPIC_API_KEY`
   - `OPENROUTER_API_KEY`
   - `CLERK_SECRET_KEY`
   - `NANGO_SECRET_KEY`
   - `NEO4J_PASSWORD`
   - `RABBITMQ_PASSWORD`

3. Reference secrets in environment variables as: `${SECRET_NAME}`

## Step 5: Update docker-compose.yml for Coolify

If needed, you can create a `docker-compose.coolify.yml` override file, or modify the existing one to add the app-services container:

```yaml
  app-services:
    build:
      context: ../../
      dockerfile: Dockerfile
    container_name: intellibooks-app-services
    environment:
      - PYTHONPATH=/app
      - DATABASE_URL=postgresql://admin:${DB_PASSWORD}@postgres:5432/intellibooks
      - REDIS_URL=redis://redis:6379
      - QDRANT_HOST=qdrant
      - QDRANT_PORT=6333
      - NEO4J_URI=bolt://neo4j:7687
      - NEO4J_USER=${NEO4J_USER}
      - NEO4J_PASSWORD=${NEO4J_PASSWORD}
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - ANTHROPIC_API_KEY=${ANTHROPIC_API_KEY}
      - OPENROUTER_API_KEY=${OPENROUTER_API_KEY}
      - DEFAULT_LLM_PROVIDER=${DEFAULT_LLM_PROVIDER:-openrouter}
      - CLERK_SECRET_KEY=${CLERK_SECRET_KEY}
      - NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=${NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY}
      - NEXT_PUBLIC_NANGO_PUBLIC_KEY=${NEXT_PUBLIC_NANGO_PUBLIC_KEY}
      - NANGO_SECRET_KEY=${NANGO_SECRET_KEY}
      - NEXT_PUBLIC_WS_URL=${NEXT_PUBLIC_WS_URL}
      - NEXT_PUBLIC_RAG_URL=${NEXT_PUBLIC_RAG_URL}
    ports:
      - "3000:3000"
      - "3001:3001"
      - "8001:8001"
      - "8002:8002"
      - "8004:8004"
      - "8005:8005"
      - "8006:8006"
      - "8007:8007"
      - "8008:8008"
      - "8009:8009"
      - "8010:8010"
      - "8011:8011"
      - "8012:8012"
      - "8013:8013"
      - "8014:8014"
      - "8016:8016"
      - "8020:8020"
      - "8765:8765"
      - "8766:8766"
      - "8767:8767"
      - "8768:8768"
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
      qdrant:
        condition: service_healthy
      neo4j:
        condition: service_healthy
    networks:
      - intellibooks-network
    restart: unless-stopped
    profiles:
      - app
```

## Step 6: Configure Resource Limits (Optional)

In Coolify resource settings:

1. Set **CPU limits** per service (optional)
2. Set **Memory limits** per service (optional)
3. Configure **Restart policy**: `always` or `unless-stopped`

## Step 7: Deploy

1. Click **"Deploy"** or **"Redeploy"** button
2. Monitor deployment progress in real-time
3. Check logs for each service
4. Verify all containers are running

## Step 8: Verify Deployment

### Check Service Status

1. In Coolify dashboard, verify all containers show "Running"
2. Check resource usage (CPU, Memory)
3. Review logs for any errors

### Test Endpoints

```bash
# Get VM IP
VM_IP="YOUR_VM_EXTERNAL_IP"

# Test UI
curl http://$VM_IP:3000

# Test RAG Service
curl http://$VM_IP:8002/health

# Test Agent Factory
curl http://$VM_IP:8007/health

# Test WebSocket (use browser console)
# ws://$VM_IP:8004
```

### Access UI

1. Open browser: `http://YOUR_VM_EXTERNAL_IP:3000`
2. Verify UI loads correctly
3. Test authentication flow

## Step 9: Database Initialization

The init scripts in `infrastructure/docker/init-scripts/` will run automatically when PostgreSQL starts for the first time.

To verify:

```bash
# Access PostgreSQL container via Coolify terminal
docker exec -it intellibooks-postgres psql -U admin -d intellibooks

# Check tables
\dt

# Exit
\q
```

## Troubleshooting

### Services Not Starting

1. Check logs in Coolify UI (click on service → Logs)
2. Verify environment variables are set correctly
3. Check Docker logs: `docker logs <container-name>`

### Database Connection Issues

1. Verify `DATABASE_URL` environment variable
2. Check PostgreSQL container is running
3. Verify network connectivity between services
4. Check PostgreSQL logs for connection errors

### Port Conflicts

1. Check firewall rules in GCP Console
2. Verify ports are not used by other services
3. Use Coolify's port mapping feature

### Build Failures

1. Check Dockerfile syntax
2. Verify all dependencies are in requirements.txt
3. Check build logs for specific errors
4. Ensure sufficient disk space on VM

### Memory Issues

1. Monitor resource usage in Coolify dashboard
2. Adjust service resource limits
3. Consider upgrading VM if needed

## Environment Variables Reference

See `deployment/coolify/env.template` for complete list of all environment variables.

## Next Steps

1. **Configure Domain** (Optional): Add domain and configure SSL via Coolify
2. **Set Up Backups**: Configure database and volume backups
3. **Monitor Performance**: Set up alerts and monitoring
4. **Security Hardening**: Configure firewall rules and security settings

## Support

For issues:
- Check service-specific README files in `services/*/README.md`
- Review Coolify logs
- Check GCP VM logs

