# Intellibooks Studio - Google Cloud Run Deployment Plan

> **Last Updated**: January 6, 2026
> **Target Platform**: Google Cloud Run + Managed Services
> **Architecture**: Microservices with 15+ services

---

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Service Inventory](#service-inventory)
3. [Deployment Strategy](#deployment-strategy)
4. [Infrastructure Mapping](#infrastructure-mapping)
5. [Service Configuration](#service-configuration)
6. [Networking & Security](#networking--security)
7. [CI/CD Pipeline](#cicd-pipeline)
8. [Cost Estimation](#cost-estimation)
9. [Migration Steps](#migration-steps)
10. [Monitoring & Observability](#monitoring--observability)

---

## 1. Architecture Overview

### Current Local Architecture
```
┌─────────────────────────────────────────────────────────────────┐
│                    LOCAL DEVELOPMENT STACK                       │
├──────────────────┬──────────────────┬───────────────────────────┤
│  Frontend (3000) │  15+ Services    │  Infrastructure           │
│  • Next.js UI    │  • Python APIs   │  • PostgreSQL + pgvector  │
│                  │  • FastAPI       │  • Redis 8                │
│                  │  • WebSockets    │  • Neo4j 5.26             │
│                  │                  │  • ChromaDB               │
│                  │                  │  • RabbitMQ 4.0           │
│                  │                  │  • Ray Cluster            │
└──────────────────┴──────────────────┴───────────────────────────┘
```

### Target Google Cloud Architecture
```
┌────────────────────────────────────────────────────────────────────┐
│                      GOOGLE CLOUD PLATFORM                          │
├────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐ │
│  │              CLOUD RUN SERVICES (15+ containers)              │ │
│  │  • Auto-scaling • Serverless • Pay-per-use                    │ │
│  └──────────────────────────────────────────────────────────────┘ │
│                              ▲                                      │
│                              │                                      │
│  ┌──────────────────────────┴────────────────────────────────┐   │
│  │                 VPC CONNECTOR                              │   │
│  │  Private networking between Cloud Run & managed services   │   │
│  └──────────────────────────┬────────────────────────────────┘   │
│                              ▼                                      │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │              MANAGED GCP SERVICES                            │  │
│  │  • Cloud SQL (PostgreSQL)    • Cloud Storage                │  │
│  │  • Memorystore (Redis)       • Cloud Scheduler              │  │
│  │  • Cloud Pub/Sub             • Secret Manager               │  │
│  │  • GKE (Ray Cluster)         • Cloud Load Balancer          │  │
│  └─────────────────────────────────────────────────────────────┘  │
│                              ▲                                      │
│                              │                                      │
│  ┌──────────────────────────┴────────────────────────────────┐   │
│  │           EXTERNAL SERVICES (3rd Party SaaS)              │   │
│  │  • Neo4j AuraDB    • Nango     • Clerk                     │   │
│  │  • Qdrant Cloud    • Sentry    • Anthropic/OpenRouter     │   │
│  └───────────────────────────────────────────────────────────┘   │
│                                                                     │
└────────────────────────────────────────────────────────────────────┘
```

---

## 2. Service Inventory

### 2.1 Cloud Run Services (15 Services)

| Service | Port | Purpose | Dependencies | CPU | Memory | Scaling |
|---------|------|---------|--------------|-----|--------|---------|
| **ui** | 3000 | Next.js frontend | WebSocket, RAG, Agent Factory, Daily Briefing, Clerk | 2 | 1 GB | 1-10 |
| **websocket-service** | 8004 | Real-time chat with WebSocket support | PostgreSQL, Redis, RAG, Clerk | 2 | 512 MB | 2-20 |
| **rag-service** | 8002 | Document processing & RAG | PostgreSQL, ChromaDB, Neo4j, Redis, Ray, Pub/Sub | 4 | 2 GB | 1-10 |
| **agents-service** | 8001 | Audio processing & intelligence queries | PostgreSQL, Anthropic API, Daily Briefing | 2 | 1 GB | 1-5 |
| **mcp-gateway** | 8005 | MCP tool router (20+ integrations) | Redis | 1 | 512 MB | 2-15 |
| **context-aggregator** | 8006 | 24h context from all sources | Nango API, RAG service | 1 | 512 MB | 1-5 |
| **agent-factory** | 8007 | Dynamic agent creation | MCP Gateway, PostgreSQL | 1 | 512 MB | 1-5 |
| **daily-briefing** | 8008 | Intelligence orchestrator | Context Aggregator, MCP Gateway, RAG, PostgreSQL, Neo4j | 2 | 1 GB | 1-5 |
| **intelligence-engine** | 8009 | Smart insights & priority scoring | Daily Briefing | 1 | 512 MB | 0-3 |
| **activity-hub** | 8011 | Activity fetching & action execution | MCP Gateway | 1 | 512 MB | 0-3 |
| **email-sender** | 8010 | Email sending via Gmail/Zoho | MCP Gateway | 1 | 256 MB | 0-5 |
| **message-sender** | 8012 | Send Slack/Teams messages | MCP Gateway | 1 | 256 MB | 0-5 |
| **task-updater** | 8013 | Update ClickUp/GitHub tasks | MCP Gateway | 1 | 256 MB | 0-5 |
| **meeting-scheduler** | 8014 | Schedule Zoom meetings | MCP Gateway | 1 | 256 MB | 0-5 |

**Total**: 14 Cloud Run services

### 2.2 GKE Service (Ray Cluster)

| Service | Purpose | Configuration |
|---------|---------|---------------|
| **ray-cluster** | Distributed document processing | 1 head node (2 CPU, 4 GB) + 2-10 worker nodes (2 CPU, 4 GB each) |

---

## 3. Deployment Strategy

### 3.1 Phased Migration Approach

#### **Phase 1: Infrastructure Setup (Week 1)**
```bash
# 1. Enable GCP APIs
gcloud services enable run.googleapis.com
gcloud services enable sqladmin.googleapis.com
gcloud services enable redis.googleapis.com
gcloud services enable pubsub.googleapis.com
gcloud services enable container.googleapis.com
gcloud services enable secretmanager.googleapis.com
gcloud services enable storage.googleapis.com

# 2. Create VPC Network
gcloud compute networks create intellibooks-vpc \
  --subnet-mode=auto \
  --bgp-routing-mode=regional

# 3. Create VPC Connector for Cloud Run
gcloud compute networks vpc-access connectors create intellibooks-connector \
  --region=us-central1 \
  --network=intellibooks-vpc \
  --range=10.8.0.0/28

# 4. Provision Cloud SQL (PostgreSQL 17)
gcloud sql instances create intellibooks-postgres \
  --database-version=POSTGRES_17 \
  --tier=db-custom-4-16384 \
  --region=us-central1 \
  --network=projects/PROJECT_ID/global/networks/intellibooks-vpc \
  --database-flags=cloudsql.enable_pgvector=on

# 5. Provision Memorystore (Redis)
gcloud redis instances create intellibooks-redis \
  --size=5 \
  --region=us-central1 \
  --network=intellibooks-vpc \
  --redis-version=redis_7_0

# 6. Create Cloud Storage buckets
gsutil mb -l us-central1 gs://intellibooks-attachments
gsutil mb -l us-central1 gs://intellibooks-audio
gsutil mb -l us-central1 gs://intellibooks-video
gsutil mb -l us-central1 gs://intellibooks-exports

# 7. Create Pub/Sub topics (replaces RabbitMQ)
gcloud pubsub topics create document-processing
gcloud pubsub topics create insight-generation
gcloud pubsub subscriptions create document-processing-sub --topic=document-processing
gcloud pubsub subscriptions create insight-generation-sub --topic=insight-generation
```

#### **Phase 2: External Services Setup (Week 1-2)**

**2.1 Neo4j AuraDB**
- Sign up at https://neo4j.com/cloud/platform/aura-graph-database/
- Create Professional tier instance
- Configuration:
  - Memory: 8 GB
  - Storage: 32 GB
  - Region: us-central1 (Google Cloud)
- Install APOC plugin
- Save connection URI and credentials

**2.2 Qdrant Cloud (Optional - can use ChromaDB on Cloud Run)**
- Sign up at https://qdrant.tech/pricing/
- Create cluster in GCP us-central1
- Save API endpoint and key

**2.3 Verify Third-Party SaaS**
- ✅ Nango: Confirm API key and OAuth apps
- ✅ Clerk: Verify production environment
- ✅ Sentry: Create GCP project
- ✅ Anthropic/OpenRouter: Confirm API keys

#### **Phase 3: Secret Management (Week 2)**

```bash
# Store all secrets in Secret Manager
echo -n "your-postgres-password" | gcloud secrets create postgres-password --data-file=-
echo -n "postgresql://admin:PASSWORD@/intellibooks?host=/cloudsql/PROJECT:REGION:intellibooks-postgres" | gcloud secrets create database-url --data-file=-
echo -n "redis://REDIS_IP:6379" | gcloud secrets create redis-url --data-file=-
echo -n "bolt://neo4j-aura-host:7687" | gcloud secrets create neo4j-uri --data-file=-
echo -n "sk-ant-..." | gcloud secrets create anthropic-api-key --data-file=-
echo -n "sk-or-..." | gcloud secrets create openrouter-api-key --data-file=-
echo -n "nango_secret_..." | gcloud secrets create nango-secret-key --data-file=-
echo -n "clerk_..." | gcloud secrets create clerk-secret-key --data-file=-

# Grant Cloud Run service account access
gcloud secrets add-iam-policy-binding postgres-password \
  --member="serviceAccount:PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
  --role="roles/secretmanager.secretAccessor"
```

#### **Phase 4: Build & Push Docker Images (Week 2)**

```bash
# Configure Artifact Registry
gcloud artifacts repositories create intellibooks \
  --repository-format=docker \
  --location=us-central1

# Build and push all service images
cd services/rag
docker build -t us-central1-docker.pkg.dev/PROJECT_ID/intellibooks/rag-service:latest .
docker push us-central1-docker.pkg.dev/PROJECT_ID/intellibooks/rag-service:latest

# Repeat for all 14 services
# ui, websocket, agents, mcp-gateway, context-aggregator, agent-factory,
# daily-briefing, intelligence-engine, activity-hub, email-sender,
# message-sender, task-updater, meeting-scheduler
```

#### **Phase 5: Deploy Services to Cloud Run (Week 3)**

**Deploy Order** (to respect dependencies):

1. **Foundation Services** (no dependencies):
```bash
# MCP Gateway
gcloud run deploy mcp-gateway \
  --image=us-central1-docker.pkg.dev/PROJECT_ID/intellibooks/mcp-gateway:latest \
  --region=us-central1 \
  --vpc-connector=intellibooks-connector \
  --allow-unauthenticated \
  --min-instances=1 \
  --max-instances=10 \
  --cpu=1 \
  --memory=512Mi \
  --set-secrets=REDIS_URL=redis-url:latest \
  --set-env-vars=PORT=8005
```

2. **Core Services**:
```bash
# RAG Service
gcloud run deploy rag-service \
  --image=us-central1-docker.pkg.dev/PROJECT_ID/intellibooks/rag-service:latest \
  --region=us-central1 \
  --vpc-connector=intellibooks-connector \
  --allow-unauthenticated \
  --min-instances=1 \
  --max-instances=10 \
  --cpu=4 \
  --memory=2Gi \
  --timeout=3600 \
  --set-cloudsql-instances=PROJECT_ID:us-central1:intellibooks-postgres \
  --set-secrets=DATABASE_URL=database-url:latest,ANTHROPIC_API_KEY=anthropic-api-key:latest \
  --set-env-vars=NEO4J_URI=bolt://neo4j-aura-host:7687,CHROMA_HOST=chroma-service,PORT=8002

# Context Aggregator
gcloud run deploy context-aggregator \
  --image=us-central1-docker.pkg.dev/PROJECT_ID/intellibooks/context-aggregator:latest \
  --region=us-central1 \
  --vpc-connector=intellibooks-connector \
  --allow-unauthenticated \
  --min-instances=1 \
  --max-instances=5 \
  --cpu=1 \
  --memory=512Mi \
  --set-secrets=NANGO_SECRET_KEY=nango-secret-key:latest \
  --set-env-vars=MCP_GATEWAY_URL=https://mcp-gateway-SERVICE_ID.run.app,PORT=8006
```

3. **Intelligence Services**:
```bash
# Daily Briefing
gcloud run deploy daily-briefing \
  --image=us-central1-docker.pkg.dev/PROJECT_ID/intellibooks/daily-briefing:latest \
  --region=us-central1 \
  --vpc-connector=intellibooks-connector \
  --allow-unauthenticated \
  --min-instances=1 \
  --max-instances=5 \
  --cpu=2 \
  --memory=1Gi \
  --set-cloudsql-instances=PROJECT_ID:us-central1:intellibooks-postgres \
  --set-secrets=DATABASE_URL=database-url:latest,ANTHROPIC_API_KEY=anthropic-api-key:latest,NANGO_SECRET_KEY=nango-secret-key:latest \
  --set-env-vars=CONTEXT_AGGREGATOR_URL=https://context-aggregator-SERVICE_ID.run.app,MCP_GATEWAY_URL=https://mcp-gateway-SERVICE_ID.run.app,PORT=8008

# Agents Service
gcloud run deploy agents-service \
  --image=us-central1-docker.pkg.dev/PROJECT_ID/intellibooks/agents-service:latest \
  --region=us-central1 \
  --vpc-connector=intellibooks-connector \
  --allow-unauthenticated \
  --min-instances=1 \
  --max-instances=5 \
  --cpu=2 \
  --memory=1Gi \
  --set-cloudsql-instances=PROJECT_ID:us-central1:intellibooks-postgres \
  --set-secrets=DATABASE_URL=database-url:latest,ANTHROPIC_API_KEY=anthropic-api-key:latest \
  --set-env-vars=DAILY_BRIEFING_URL=https://daily-briefing-SERVICE_ID.run.app,PORT=8001
```

4. **Communication Services**:
```bash
# WebSocket Service
gcloud run deploy websocket-service \
  --image=us-central1-docker.pkg.dev/PROJECT_ID/intellibooks/websocket-service:latest \
  --region=us-central1 \
  --vpc-connector=intellibooks-connector \
  --allow-unauthenticated \
  --min-instances=2 \
  --max-instances=20 \
  --cpu=2 \
  --memory=512Mi \
  --timeout=3600 \
  --set-cloudsql-instances=PROJECT_ID:us-central1:intellibooks-postgres \
  --set-secrets=DATABASE_URL=database-url:latest,REDIS_URL=redis-url:latest,CLERK_SECRET_KEY=clerk-secret-key:latest \
  --set-env-vars=RAG_SERVICE_URL=https://rag-service-SERVICE_ID.run.app,PORT=8004
```

5. **Frontend**:
```bash
# UI (Next.js)
gcloud run deploy ui \
  --image=us-central1-docker.pkg.dev/PROJECT_ID/intellibooks/ui:latest \
  --region=us-central1 \
  --allow-unauthenticated \
  --min-instances=1 \
  --max-instances=10 \
  --cpu=2 \
  --memory=1Gi \
  --set-env-vars=NEXT_PUBLIC_WS_URL=https://websocket-service-SERVICE_ID.run.app,NEXT_PUBLIC_RAG_URL=https://rag-service-SERVICE_ID.run.app,NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_test_...
```

#### **Phase 6: Deploy Ray Cluster to GKE (Week 3)**

```bash
# Create GKE cluster
gcloud container clusters create intellibooks-ray \
  --region=us-central1 \
  --num-nodes=1 \
  --machine-type=e2-standard-4 \
  --enable-autoscaling \
  --min-nodes=1 \
  --max-nodes=10 \
  --network=intellibooks-vpc

# Install Ray operator
kubectl create -k "github.com/ray-project/kuberay/ray-operator/config/default?ref=v1.0.0"

# Deploy Ray cluster
kubectl apply -f - <<EOF
apiVersion: ray.io/v1
kind: RayCluster
metadata:
  name: intellibooks-ray-cluster
spec:
  rayVersion: '2.44.1'
  headGroupSpec:
    replicas: 1
    rayStartParams:
      dashboard-host: '0.0.0.0'
    template:
      spec:
        containers:
        - name: ray-head
          image: rayproject/ray:2.44.1-py312
          resources:
            limits:
              cpu: "2"
              memory: "4Gi"
            requests:
              cpu: "2"
              memory: "4Gi"
          ports:
          - containerPort: 6379
          - containerPort: 8265
          - containerPort: 10001
  workerGroupSpecs:
  - replicas: 2
    minReplicas: 1
    maxReplicas: 10
    rayStartParams: {}
    template:
      spec:
        containers:
        - name: ray-worker
          image: rayproject/ray:2.44.1-py312
          resources:
            limits:
              cpu: "2"
              memory: "4Gi"
            requests:
              cpu: "2"
              memory: "4Gi"
EOF
```

#### **Phase 7: Configure Cloud Scheduler (Week 3)**

```bash
# Daily briefing at 9 AM
gcloud scheduler jobs create http daily-briefing-trigger \
  --location=us-central1 \
  --schedule="0 9 * * *" \
  --uri="https://daily-briefing-SERVICE_ID.run.app/api/daily-briefing/generate?user_id=system&hours=24" \
  --http-method=POST \
  --oidc-service-account-email=PROJECT_NUMBER-compute@developer.gserviceaccount.com
```

#### **Phase 8: Setup Load Balancer & Custom Domain (Week 4)**

```bash
# Reserve static IP
gcloud compute addresses create intellibooks-ip --global

# Configure SSL certificate
gcloud compute ssl-certificates create intellibooks-ssl \
  --domains=app.intellibooks.studio

# Create backend service for UI
gcloud compute backend-services create intellibooks-ui-backend \
  --protocol=HTTP \
  --port-name=http \
  --timeout=30s \
  --global

# Create URL map
gcloud compute url-maps create intellibooks-urlmap \
  --default-service=intellibooks-ui-backend

# Create target proxy
gcloud compute target-https-proxies create intellibooks-https-proxy \
  --ssl-certificates=intellibooks-ssl \
  --url-map=intellibooks-urlmap

# Create forwarding rule
gcloud compute forwarding-rules create intellibooks-https-rule \
  --address=intellibooks-ip \
  --target-https-proxy=intellibooks-https-proxy \
  --global \
  --ports=443
```

---

## 4. Infrastructure Mapping

### 4.1 Database Migration

| Local | GCP Service | Configuration |
|-------|-------------|---------------|
| PostgreSQL 17 + pgvector | Cloud SQL for PostgreSQL | Instance: db-custom-4-16384 (4 vCPU, 16 GB RAM)<br>Storage: 100 GB SSD<br>Backups: Daily automated<br>Extensions: pgvector |
| Redis 8 | Memorystore for Redis | Tier: Standard (HA)<br>Memory: 5 GB<br>Version: Redis 7.0 |
| Neo4j 5.26 | Neo4j AuraDB Professional | Memory: 8 GB<br>Storage: 32 GB<br>Region: us-central1 |
| ChromaDB | Self-hosted on Cloud Run | CPU: 2, Memory: 2 GB<br>Persistent disk: 50 GB |
| Qdrant | Qdrant Cloud | Cluster: 4 GB RAM<br>Region: gcp-us-central1 |
| RabbitMQ 4.0 | Cloud Pub/Sub | Topics: document-processing, insight-generation<br>Message retention: 7 days |
| Ray Cluster | GKE with Ray Operator | 1 head node + 2-10 workers<br>Autoscaling enabled |

### 4.2 Storage Migration

| Data Type | Local | GCP Service | Bucket Name |
|-----------|-------|-------------|-------------|
| Attachments (emails, docs) | ./data/attachments | Cloud Storage | gs://intellibooks-attachments |
| Audio files | ./data/audio | Cloud Storage | gs://intellibooks-audio |
| Generated videos | ./data/video | Cloud Storage | gs://intellibooks-video |
| Daily briefing exports | ./data/exports | Cloud Storage | gs://intellibooks-exports |

---

## 5. Service Configuration

### 5.1 Environment Variables Template

Each Cloud Run service will have these environment variables:

```bash
# Service Configuration
PORT=8XXX
SERVICE_NAME=service-name
DEBUG=false

# Database
DATABASE_URL=secret://database-url
POSTGRES_HOST=/cloudsql/PROJECT:REGION:intellibooks-postgres
POSTGRES_PORT=5432
POSTGRES_DB=intellibooks
POSTGRES_USER=admin
POSTGRES_PASSWORD=secret://postgres-password

# Redis
REDIS_URL=secret://redis-url

# Neo4j (for services that need it)
NEO4J_URI=secret://neo4j-uri
NEO4J_USER=neo4j
NEO4J_PASSWORD=secret://neo4j-password

# Vector Databases
CHROMA_HOST=chroma-service-SERVICE_ID.run.app
CHROMA_PORT=8000
QDRANT_URL=https://your-cluster.qdrant.io

# Storage
ATTACHMENT_STORAGE_PATH=gs://intellibooks-attachments
AUDIO_STORAGE_PATH=gs://intellibooks-audio
VIDEO_STORAGE_PATH=gs://intellibooks-video
JSON_EXPORT_PATH=gs://intellibooks-exports

# Service URLs
RAG_SERVICE_URL=https://rag-service-SERVICE_ID.run.app
WEBSOCKET_SERVICE_URL=https://websocket-service-SERVICE_ID.run.app
MCP_GATEWAY_URL=https://mcp-gateway-SERVICE_ID.run.app
CONTEXT_AGGREGATOR_URL=https://context-aggregator-SERVICE_ID.run.app
AGENT_FACTORY_URL=https://agent-factory-SERVICE_ID.run.app
DAILY_BRIEFING_URL=https://daily-briefing-SERVICE_ID.run.app
AGENTS_SERVICE_URL=https://agents-service-SERVICE_ID.run.app

# LLM Providers
ANTHROPIC_API_KEY=secret://anthropic-api-key
OPENROUTER_API_KEY=secret://openrouter-api-key
OPENAI_API_KEY=secret://openai-api-key
DEFAULT_LLM_PROVIDER=openrouter
OPENROUTER_MODEL=anthropic/claude-sonnet-4

# Authentication
CLERK_SECRET_KEY=secret://clerk-secret-key
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_test_...

# OAuth
NANGO_SECRET_KEY=secret://nango-secret-key
NANGO_API_URL=https://api.nango.dev

# Observability
SENTRY_DSN=secret://sentry-dsn
NEXT_PUBLIC_SENTRY_DSN=https://...@sentry.io/...

# Message Queue (Cloud Pub/Sub)
PUBSUB_PROJECT_ID=PROJECT_ID
DOCUMENT_PROCESSING_TOPIC=document-processing
INSIGHT_GENERATION_TOPIC=insight-generation

# Ray Cluster
RAY_ADDRESS=ray://ray-cluster-head.default.svc.cluster.local:10001
```

### 5.2 Dockerfile Optimizations

Each service needs a Cloud Run-optimized Dockerfile:

**Example: services/rag/Dockerfile.cloudrun**
```dockerfile
# Use Python 3.12 slim image
FROM python:3.12-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Install Google Cloud Storage support
RUN pip install google-cloud-storage google-cloud-pubsub

# Set Python path
ENV PYTHONPATH=/app

# Cloud Run will set PORT environment variable
ENV PORT=8002

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s \
  CMD curl -f http://localhost:${PORT}/health || exit 1

# Run the service
CMD exec uvicorn services.rag.src.api.main:app --host 0.0.0.0 --port ${PORT}
```

---

## 6. Networking & Security

### 6.1 VPC Configuration

```
┌─────────────────────────────────────────────────────────────┐
│                    intellibooks-vpc                          │
│                  Subnet: 10.0.0.0/16                         │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  VPC Connector (10.8.0.0/28)                          │  │
│  │  • Connects Cloud Run to VPC                          │  │
│  │  • Min: 2 instances, Max: 10 instances                │  │
│  └──────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  Private IP Resources                                 │  │
│  │  • Cloud SQL: 10.0.1.X                                │  │
│  │  • Memorystore Redis: 10.0.2.X                        │  │
│  │  • GKE Ray Cluster: 10.0.3.0/24                       │  │
│  └──────────────────────────────────────────────────────┘  │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

### 6.2 Firewall Rules

```bash
# Allow ingress from Cloud Run to Cloud SQL
gcloud compute firewall-rules create allow-cloudrun-to-cloudsql \
  --network=intellibooks-vpc \
  --allow=tcp:5432 \
  --source-ranges=10.8.0.0/28 \
  --target-tags=cloudsql

# Allow ingress from Cloud Run to Memorystore
gcloud compute firewall-rules create allow-cloudrun-to-redis \
  --network=intellibooks-vpc \
  --allow=tcp:6379 \
  --source-ranges=10.8.0.0/28 \
  --target-tags=redis

# Allow GKE to communicate internally
gcloud compute firewall-rules create allow-gke-internal \
  --network=intellibooks-vpc \
  --allow=tcp,udp,icmp \
  --source-ranges=10.0.3.0/24
```

### 6.3 IAM Roles

```bash
# Cloud Run service account needs:
# - Secret Manager Secret Accessor
# - Cloud SQL Client
# - Storage Object Admin
# - Pub/Sub Publisher/Subscriber

gcloud projects add-iam-policy-binding PROJECT_ID \
  --member="serviceAccount:PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
  --role="roles/secretmanager.secretAccessor"

gcloud projects add-iam-policy-binding PROJECT_ID \
  --member="serviceAccount:PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
  --role="roles/cloudsql.client"

gcloud projects add-iam-policy-binding PROJECT_ID \
  --member="serviceAccount:PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
  --role="roles/storage.objectAdmin"

gcloud projects add-iam-policy-binding PROJECT_ID \
  --member="serviceAccount:PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
  --role="roles/pubsub.publisher"

gcloud projects add-iam-policy-binding PROJECT_ID \
  --member="serviceAccount:PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
  --role="roles/pubsub.subscriber"
```

---

## 7. CI/CD Pipeline

### 7.1 Cloud Build Configuration

**cloudbuild.yaml**
```yaml
steps:
  # Build all service images in parallel
  - name: 'gcr.io/cloud-builders/docker'
    id: 'build-ui'
    args:
      - 'build'
      - '-t'
      - 'us-central1-docker.pkg.dev/$PROJECT_ID/intellibooks/ui:$COMMIT_SHA'
      - '-t'
      - 'us-central1-docker.pkg.dev/$PROJECT_ID/intellibooks/ui:latest'
      - '-f'
      - 'apps/ui/Dockerfile.cloudrun'
      - 'apps/ui'
    waitFor: ['-']

  - name: 'gcr.io/cloud-builders/docker'
    id: 'build-rag'
    args:
      - 'build'
      - '-t'
      - 'us-central1-docker.pkg.dev/$PROJECT_ID/intellibooks/rag-service:$COMMIT_SHA'
      - '-t'
      - 'us-central1-docker.pkg.dev/$PROJECT_ID/intellibooks/rag-service:latest'
      - '-f'
      - 'services/rag/Dockerfile.cloudrun'
      - 'services/rag'
    waitFor: ['-']

  # ... repeat for all 14 services ...

  # Push all images
  - name: 'gcr.io/cloud-builders/docker'
    id: 'push-images'
    args:
      - 'push'
      - '--all-tags'
      - 'us-central1-docker.pkg.dev/$PROJECT_ID/intellibooks/ui'
    waitFor: ['build-ui', 'build-rag']

  # Deploy to Cloud Run
  - name: 'gcr.io/google.com/cloudsdktool/cloud-sdk'
    id: 'deploy-ui'
    entrypoint: gcloud
    args:
      - 'run'
      - 'deploy'
      - 'ui'
      - '--image=us-central1-docker.pkg.dev/$PROJECT_ID/intellibooks/ui:$COMMIT_SHA'
      - '--region=us-central1'
      - '--platform=managed'
    waitFor: ['push-images']

  # ... repeat deploy for all services ...

options:
  machineType: 'E2_HIGHCPU_8'
  logging: CLOUD_LOGGING_ONLY

timeout: '3600s'
```

### 7.2 GitHub Actions Workflow

**.github/workflows/deploy-production.yml**
```yaml
name: Deploy to GCP Cloud Run

on:
  push:
    branches:
      - main

env:
  PROJECT_ID: ${{ secrets.GCP_PROJECT_ID }}
  REGION: us-central1

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Authenticate to Google Cloud
        uses: google-github-actions/auth@v2
        with:
          credentials_json: ${{ secrets.GCP_SA_KEY }}

      - name: Set up Cloud SDK
        uses: google-github-actions/setup-gcloud@v2

      - name: Configure Docker for Artifact Registry
        run: |
          gcloud auth configure-docker us-central1-docker.pkg.dev

      - name: Build and Deploy
        run: |
          gcloud builds submit --config=cloudbuild.yaml .
```

---

## 8. Cost Estimation

### 8.1 Monthly Cost Breakdown (Estimated)

| Service | Configuration | Monthly Cost (USD) |
|---------|---------------|-------------------|
| **Cloud Run Services (14)** | Varies by traffic | $200-500 |
| • ui | 1-10 instances, 2 CPU, 1 GB | $50-100 |
| • websocket-service | 2-20 instances, 2 CPU, 512 MB | $40-80 |
| • rag-service | 1-10 instances, 4 CPU, 2 GB | $60-150 |
| • Other services | 0-5 instances each | $50-170 |
| **Cloud SQL (PostgreSQL)** | db-custom-4-16384, 100 GB | $300-400 |
| **Memorystore (Redis)** | Standard 5 GB | $150-200 |
| **GKE (Ray Cluster)** | 1-10 nodes, e2-standard-4 | $150-1,500 |
| **Cloud Storage** | 500 GB, 10k ops/month | $10-30 |
| **Cloud Pub/Sub** | 10M messages/month | $40-80 |
| **VPC Networking** | VPC connector, egress | $20-50 |
| **Load Balancer** | HTTPS forwarding | $20-40 |
| **Secret Manager** | 20 secrets, 1k accesses | $1-5 |
| **Cloud Scheduler** | 1 job | $0.10 |
| **Neo4j AuraDB** | Professional 8 GB | $299 |
| **Qdrant Cloud** | 4 GB cluster (optional) | $120 |
| **Nango** | Pro plan | $99 |
| **Clerk** | Production plan | $25+ (based on MAU) |
| **Sentry** | Team plan | $26 |
| **Anthropic/OpenRouter** | API usage | $100-1,000 (varies) |
| **TOTAL (Low Traffic)** | | **$1,600-2,500/month** |
| **TOTAL (High Traffic)** | | **$3,000-5,000/month** |

### 8.2 Cost Optimization Strategies

1. **Use Cloud Run min-instances strategically**
   - Only critical services (websocket, mcp-gateway) need min-instances > 0
   - Others can scale to zero

2. **GKE Autoscaling**
   - Use Cluster Autoscaler for Ray workers
   - Scale to 1 node during off-peak hours

3. **Cloud SQL**
   - Use read replicas only if needed
   - Consider automatic storage increase

4. **Reserved Instances**
   - After 3 months, evaluate committed use discounts for Cloud SQL and GKE

5. **Cloud CDN**
   - Enable for static assets from UI service

---

## 9. Migration Steps

### 9.1 Pre-Migration Checklist

- [ ] **Data Export**: Export PostgreSQL database
  ```bash
  docker exec intellibooks-postgres pg_dump -U admin intellibooks > backup.sql
  ```

- [ ] **Neo4j Export**: Backup Neo4j knowledge graph
  ```bash
  docker exec intellibooks-neo4j neo4j-admin database dump neo4j --to-path=/backups
  ```

- [ ] **Test External Services**: Verify Nango, Clerk, Anthropic APIs work

- [ ] **Document Service URLs**: Map all current service endpoints

- [ ] **Create Migration Runbook**: Step-by-step execution plan

### 9.2 Migration Execution

**Week 1: Infrastructure**
- Day 1-2: Provision Cloud SQL, Memorystore, GCS buckets
- Day 3-4: Setup Neo4j AuraDB, Qdrant Cloud
- Day 5: Configure VPC, Secret Manager, IAM

**Week 2: Container Preparation**
- Day 1-3: Create Cloud Run optimized Dockerfiles
- Day 4-5: Build and test images locally

**Week 3: Deployment**
- Day 1: Deploy foundation services (mcp-gateway, rag)
- Day 2: Deploy core services (agents, context-aggregator)
- Day 3: Deploy intelligence services (daily-briefing, intelligence-engine)
- Day 4: Deploy communication services (websocket, ui)
- Day 5: Deploy GKE Ray cluster

**Week 4: Testing & Cutover**
- Day 1-2: End-to-end testing
- Day 3: Performance tuning
- Day 4: DNS cutover and monitoring
- Day 5: Post-migration validation

### 9.3 Rollback Plan

If deployment fails:
1. **DNS Rollback**: Point domain back to old infrastructure
2. **Service Rollback**: Use previous Docker image tags
3. **Data Restore**: Import PostgreSQL backup to local

---

## 10. Monitoring & Observability

### 10.1 Cloud Monitoring Setup

```bash
# Create uptime checks for all services
gcloud monitoring uptime-checks create https-check-ui \
  --display-name="UI Service Health" \
  --resource-type=uptime-url \
  --monitored-resource=https://ui-SERVICE_ID.run.app/health

# Create alert policies
gcloud alpha monitoring policies create \
  --notification-channels=CHANNEL_ID \
  --display-name="Cloud Run CPU > 80%" \
  --condition-threshold-value=0.8 \
  --condition-threshold-duration=300s \
  --condition-display-name="CPU utilization"
```

### 10.2 Logging Strategy

```python
# Structured logging for Cloud Logging
import logging
import json
from google.cloud import logging as cloud_logging

client = cloud_logging.Client()
client.setup_logging()

logger = logging.getLogger(__name__)

# Log with trace context for distributed tracing
logger.info("Processing request", extra={
    "user_id": user_id,
    "service": "rag-service",
    "trace": f"projects/{PROJECT_ID}/traces/{trace_id}"
})
```

### 10.3 Metrics Dashboard

Create a custom dashboard in Cloud Console:
- **Service Health**: Request count, error rate, latency (p50, p95, p99)
- **Resource Usage**: CPU, Memory, Network I/O per service
- **Database**: Cloud SQL connections, query latency, disk usage
- **Cache**: Redis hit rate, memory usage
- **Message Queue**: Pub/Sub message backlog, publish/subscribe latency
- **External APIs**: Anthropic/OpenRouter API call count, latency, errors

### 10.4 Alerting Rules

1. **Service Down**: Any service returns 5xx for > 5 minutes
2. **High Latency**: p95 latency > 5 seconds for > 10 minutes
3. **Database Issues**: Cloud SQL CPU > 90% or connections > 80%
4. **Memory Pressure**: Any service OOM killed
5. **Cost Spike**: Daily spend > 2x average

---

## Conclusion

This deployment plan provides a comprehensive roadmap to migrate Intellibooks Studio from local Docker Compose to Google Cloud Run with managed services. The architecture leverages:

- **14 Cloud Run services** for auto-scaling, serverless compute
- **GKE** for Ray cluster (distributed processing)
- **Managed databases** (Cloud SQL, Memorystore, Neo4j AuraDB)
- **Cloud-native services** (Pub/Sub, Storage, Scheduler, Secret Manager)
- **External SaaS** (Nango, Clerk, Sentry for specialized needs)

**Estimated Timeline**: 4 weeks
**Estimated Monthly Cost**: $1,600-5,000 (based on traffic)
**Scalability**: Auto-scales from 0 to hundreds of instances
**Reliability**: 99.95% uptime SLA from Cloud Run

Next steps: Review and approve this plan, then begin Phase 1 infrastructure provisioning.
