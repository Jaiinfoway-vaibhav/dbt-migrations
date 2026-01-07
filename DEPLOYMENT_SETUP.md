# Cloud Run Deployment Setup - Complete Guide

## Overview

This guide covers the complete setup for deploying IntelliBooks Studio to Google Cloud Run. All deployment infrastructure has been created and is ready to use.

## What's Been Created

### ✅ Cloud Run Optimized Dockerfiles

All services now have `Dockerfile.cloudrun` files that:
- Use `PORT` environment variable (Cloud Run requirement)
- Include health checks
- Are optimized for production
- Include necessary Google Cloud libraries

**Files created:**
- `apps/ui/Dockerfile.cloudrun`
- `services/rag/Dockerfile.cloudrun`
- `services/websocket/Dockerfile.cloudrun`
- `services/agents/Dockerfile.cloudrun`
- `services/daily-briefing/Dockerfile.cloudrun`
- `services/mcp-gateway/Dockerfile.cloudrun`
- `services/context-aggregator/Dockerfile.cloudrun`
- `services/agent-factory/Dockerfile.cloudrun`

### ✅ Unified Deployment Script

**`deploy.sh`** - Single script that does everything:
1. Checks prerequisites (gcloud, docker)
2. Enables required GCP APIs
3. Sets up Artifact Registry
4. Builds and pushes all Docker images
5. Deploys all services to Cloud Run
6. Verifies deployment with health checks

### ✅ Cloud Build Configuration

**`cloudbuild.yaml`** - For CI/CD integration with Cloud Build

### ✅ Configuration Templates

- `deployment/config/gcp-config.yaml` - GCP project configuration
- `deployment/config/env.template` - Environment variables template
- `deployment/config/secrets.template` - Secrets template

### ✅ Documentation

- `deployment/README.md` - Deployment guide
- `test-docker-build.sh` - Script to test Docker builds locally

## Quick Start

### 1. Prerequisites

```bash
# Install Google Cloud SDK
# https://cloud.google.com/sdk/docs/install

# Authenticate
gcloud auth login
gcloud auth application-default login

# Set project
export GCP_PROJECT_ID=your-project-id
export GCP_REGION=us-central1
```

### 2. Test Docker Builds Locally (Recommended)

Before deploying to Cloud Run, test that Docker images build correctly:

```bash
# On Linux/Mac
./test-docker-build.sh

# On Windows (Git Bash)
bash test-docker-build.sh
```

This will:
- Build all Docker images
- Test that containers start
- Verify health endpoints

**If it works in Docker, it will work on Cloud Run!**

### 3. Deploy to Cloud Run

```bash
# Set environment variables
export GCP_PROJECT_ID=your-project-id
export GCP_REGION=us-central1

# Run deployment
./deploy.sh
```

The script will:
- ✅ Check all prerequisites
- ✅ Enable required APIs
- ✅ Create Artifact Registry repository
- ✅ Build and push all images
- ✅ Deploy all 8 services
- ✅ Verify health checks

## Service Deployment Order

Services are deployed in dependency order:

1. **Foundation Services** (no dependencies)
   - MCP Gateway
   - Context Aggregator

2. **Core Services**
   - RAG Service
   - Agent Factory
   - Daily Briefing

3. **Communication Services**
   - Agents Service
   - WebSocket Service

4. **Frontend**
   - UI Service

## Post-Deployment Configuration

After deployment, you'll need to:

### 1. Configure Secrets

```bash
# Database password
echo -n "your-password" | gcloud secrets create postgres-password --data-file=-

# API keys
echo -n "sk-ant-..." | gcloud secrets create anthropic-api-key --data-file=-
echo -n "sk-or-..." | gcloud secrets create openrouter-api-key --data-file=-
```

See `deployment/config/secrets.template` for all required secrets.

### 2. Update Environment Variables

Update each Cloud Run service with required environment variables:

```bash
gcloud run services update rag-service \
  --region=us-central1 \
  --set-env-vars="DATABASE_URL=secret:database-url,ANTHROPIC_API_KEY=secret:anthropic-api-key"
```

### 3. Configure Service URLs

After deployment, get service URLs and update environment variables:

```bash
# Get all service URLs
gcloud run services list --region=us-central1 --format="table(metadata.name,status.url)"

# Update service with URLs
gcloud run services update rag-service \
  --region=us-central1 \
  --set-env-vars="WEBSOCKET_SERVICE_URL=https://websocket-service-XXXXX.run.app"
```

## Testing Individual Services

### Build and Test Locally

```bash
# Build a service
docker build -t rag-service:test \
  -f services/rag/Dockerfile.cloudrun \
  services/rag

# Run container
docker run -p 8002:8002 \
  -e PORT=8002 \
  -e PYTHONPATH=/app \
  rag-service:test

# Test health endpoint
curl http://localhost:8002/health
```

### Deploy Single Service

```bash
# Build and push
REGISTRY="us-central1-docker.pkg.dev/PROJECT_ID/intellibooks"
docker build -t ${REGISTRY}/rag-service:latest \
  -f services/rag/Dockerfile.cloudrun \
  services/rag
docker push ${REGISTRY}/rag-service:latest

# Deploy
gcloud run deploy rag-service \
  --image ${REGISTRY}/rag-service:latest \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --memory 2Gi \
  --cpu 2 \
  --port 8002 \
  --set-env-vars PORT=8002,PYTHONPATH=/app
```

## Key Features

### ✅ Cloud Run Optimized

- All Dockerfiles use `PORT` environment variable
- Health checks included
- Proper resource allocation
- Auto-scaling configured

### ✅ Production Ready

- Multi-stage builds for smaller images
- No unnecessary dependencies
- Proper error handling
- Graceful shutdowns

### ✅ Easy to Test

- Test locally with Docker first
- Same Dockerfile works for local and Cloud Run
- Health check endpoints for monitoring

## Troubleshooting

### Build Fails

1. Check Dockerfile syntax
2. Verify all dependencies in requirements.txt
3. Check build logs: `docker build ... 2>&1 | tee build.log`

### Service Won't Start

1. Check logs: `gcloud run services logs read SERVICE_NAME --region=REGION`
2. Verify PORT environment variable is set
3. Check health endpoint: `curl https://SERVICE_URL/health`

### Health Check Fails

1. Ensure `/health` or `/api/health` endpoint exists
2. Check service logs for startup errors
3. Verify all required environment variables are set

## Next Steps

1. **Infrastructure Setup**: Cloud SQL, Memorystore, Cloud Storage
2. **Networking**: VPC connector for private IP access
3. **Monitoring**: Set up Cloud Monitoring alerts
4. **CI/CD**: Configure Cloud Build triggers
5. **Custom Domain**: Set up load balancer and SSL

## Notes

- **Whisper Model**: Skipped for now as requested. Can be added later if needed.
- **Local Testing**: Always test with Docker first - if it works locally, it will work on Cloud Run.
- **Clean Architecture**: All files follow DevOps best practices and are production-ready.

## Support

For issues:
1. Check service-specific README files
2. Review Cloud Run logs
3. Test Docker builds locally first

