# IntelliBooks Studio - Cloud Run Deployment

This directory contains deployment configuration and scripts for deploying IntelliBooks Studio to Google Cloud Run.

## Quick Start

### Prerequisites

1. **Google Cloud SDK** installed and configured
   ```bash
   gcloud auth login
   gcloud config set project YOUR_PROJECT_ID
   ```

2. **Docker** installed and running

3. **Environment Variables** set:
   ```bash
   export GCP_PROJECT_ID=your-project-id
   export GCP_REGION=us-central1
   ```

### Deploy Everything

Run the unified deployment script from the project root:

```bash
./deploy.sh
```

This script will:
1. ✅ Check prerequisites
2. ✅ Enable required GCP APIs
3. ✅ Setup Artifact Registry
4. ✅ Build and push all Docker images
5. ✅ Deploy all services to Cloud Run
6. ✅ Verify deployment with health checks

## Manual Deployment Steps

If you prefer to deploy manually or need to deploy individual services:

### 1. Build and Push Images

```bash
# Set variables
export PROJECT_ID=your-project-id
export REGION=us-central1
export REPO_NAME=intellibooks
REGISTRY="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO_NAME}"

# Build and push a service
docker build -t ${REGISTRY}/rag-service:latest \
  -f services/rag/Dockerfile.cloudrun \
  services/rag
docker push ${REGISTRY}/rag-service:latest
```

### 2. Deploy to Cloud Run

```bash
gcloud run deploy rag-service \
  --image ${REGISTRY}/rag-service:latest \
  --platform managed \
  --region ${REGION} \
  --allow-unauthenticated \
  --memory 2Gi \
  --cpu 2 \
  --port 8002 \
  --set-env-vars PORT=8002,PYTHONPATH=/app
```

## Service Configuration

### Service Ports

| Service | Port | CPU | Memory |
|---------|------|-----|--------|
| UI | 3000 | 2 | 1Gi |
| WebSocket | 8004 | 2 | 512Mi |
| RAG | 8002 | 2 | 2Gi |
| Agents | 8001 | 2 | 1Gi |
| Daily Briefing | 8008 | 2 | 1Gi |
| MCP Gateway | 8005 | 1 | 512Mi |
| Context Aggregator | 8006 | 1 | 512Mi |
| Agent Factory | 8007 | 1 | 512Mi |

### Environment Variables

See `deployment/config/env.template` for all required environment variables.

### Secrets

Create secrets in Secret Manager before deploying:

```bash
# Database password
echo -n "your-password" | gcloud secrets create postgres-password --data-file=-

# API keys
echo -n "sk-ant-..." | gcloud secrets create anthropic-api-key --data-file=-
```

See `deployment/config/secrets.template` for all required secrets.

## Testing Locally with Docker

Before deploying to Cloud Run, test your Docker images locally:

```bash
# Build image
docker build -t rag-service:test -f services/rag/Dockerfile.cloudrun services/rag

# Run container
docker run -p 8002:8002 \
  -e PORT=8002 \
  -e PYTHONPATH=/app \
  rag-service:test

# Test health endpoint
curl http://localhost:8002/health
```

If it works in Docker, it will work on Cloud Run!

## Troubleshooting

### Service won't start

1. Check logs:
   ```bash
   gcloud run services logs read SERVICE_NAME --region=REGION
   ```

2. Verify environment variables are set correctly

3. Check that secrets exist in Secret Manager

### Health check fails

1. Ensure `/health` or `/api/health` endpoint exists
2. Check service logs for errors
3. Verify PORT environment variable is set

### Image build fails

1. Check Dockerfile syntax
2. Verify all dependencies are in requirements.txt
3. Check build logs for specific errors

## Next Steps

After deployment:

1. **Configure Secrets**: Set up all required secrets in Secret Manager
2. **Update Environment Variables**: Configure service URLs and other env vars
3. **Setup Infrastructure**: Cloud SQL, Memorystore, Cloud Storage buckets
4. **Configure Networking**: VPC connector for private IP access
5. **Setup Monitoring**: Cloud Monitoring alerts and dashboards

## Files Structure

```
deployment/
├── config/
│   ├── gcp-config.yaml      # GCP project configuration
│   ├── env.template          # Environment variables template
│   └── secrets.template      # Secrets template
└── README.md                 # This file
```

## Support

For issues or questions, check:
- Service-specific README files in `services/*/README.md`
- Cloud Run documentation: https://cloud.google.com/run/docs

