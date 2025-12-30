---
sidebar_position: 1
---

# Docker Deployment

Complete Docker deployment guide for Intellibooks Studio.

## Infrastructure Stack

### Current Image Versions (December 2024)

| Service | Image | Version | Purpose |
|---------|-------|---------|---------|
| PostgreSQL | `pgvector/pgvector:pg17` | 17 | Main database with vector extension |
| Redis | `redis:8-alpine` | 8 | Caching and session storage |
| Neo4j | `neo4j:5.26-community` | 5.26 | Knowledge graph storage |
| RabbitMQ | `rabbitmq:4.0-management-alpine` | 4.0 | Message queue |
| ChromaDB | `chromadb/chroma:latest` | Latest | Vector database (alternative) |
| Ray | `rayproject/ray:2.44.1-py312` | 2.44.1 | Distributed processing |
| Airflow | `apache/airflow:2.10.4` | 2.10.4 | Batch processing orchestration |

## Quick Start

### Start Infrastructure Only

```bash
cd infrastructure/docker
docker-compose up -d
```

### Start with Application Services

```bash
cd infrastructure/docker
docker-compose --profile app up -d --build
```

### Start with Development Tools

```bash
cd infrastructure/docker
docker-compose --profile app --profile tools up -d --build
```

## Service Ports

| Service | Port | URL |
|---------|------|-----|
| UI | 3000 | http://localhost:3000 |
| RAG Service | 8002 | http://localhost:8002 |
| WebSocket | 8004 | ws://localhost:8004 |
| MCP Gateway | 8005 | http://localhost:8005 |
| Context Aggregator | 8006 | http://localhost:8006 |
| Agent Factory | 8007 | http://localhost:8007 |
| PostgreSQL | 5433 | localhost:5433 |
| Redis | 6379 | localhost:6379 |
| Neo4j Browser | 7474 | http://localhost:7474 |
| Neo4j Bolt | 7687 | bolt://localhost:7687 |
| ChromaDB | 8000 | http://localhost:8000 |
| RabbitMQ | 5672 | amqp://localhost:5672 |
| RabbitMQ UI | 15672 | http://localhost:15672 |
| Ray Dashboard | 8265 | http://localhost:8265 |
| Adminer | 8080 | http://localhost:8080 |
| Redis Commander | 8081 | http://localhost:8081 |

## Docker Compose Files

### Main Stack
**Location:** `infrastructure/docker/docker-compose.yml`

Services:
- PostgreSQL with pgvector
- Redis
- ChromaDB
- RabbitMQ
- Neo4j
- Ray cluster
- Application services (profile: app)
- Dev tools (profile: tools)

### Airflow Stack
**Location:** `infrastructure/airflow/docker-compose.yml`

Services:
- Airflow webserver
- Airflow scheduler
- Airflow worker (Celery)
- Airflow triggerer
- PostgreSQL (Airflow metadata)
- Redis (Celery broker)

## Volume Management

```bash
# List volumes
docker volume ls | grep intellibooks

# Backup PostgreSQL
docker exec intellibooks-postgres pg_dump -U admin intellibooks > backup.sql

# Restore PostgreSQL
docker exec -i intellibooks-postgres psql -U admin intellibooks < backup.sql
```

## Health Checks

All services include health checks:

```bash
# Check all services
docker-compose ps

# View logs
docker-compose logs -f rag-service

# Check specific service
docker inspect --format='{{.State.Health.Status}}' intellibooks-postgres
```

## Production Considerations

### Security

1. **Change default passwords** in `.env`:
   ```bash
   DB_PASSWORD=strong_password_here
   RABBITMQ_PASSWORD=strong_password_here
   NEO4J_PASSWORD=strong_password_here
   ```

2. **Use secrets management** (Docker Secrets, Vault)

3. **Enable TLS** for all services

### Scaling

1. **Multiple Ray workers**:
   ```yaml
   ray-worker:
     deploy:
       replicas: 3
   ```

2. **Multiple Airflow workers**:
   ```yaml
   airflow-worker:
     deploy:
       replicas: 3
   ```

### Monitoring

1. Add Prometheus/Grafana for metrics
2. Use ELK stack for log aggregation
3. Configure Sentry for error tracking

## Troubleshooting

### Container Won't Start

```bash
# Check logs
docker-compose logs service-name

# Check resource usage
docker stats

# Restart service
docker-compose restart service-name
```

### Database Connection Issues

```bash
# Verify PostgreSQL is running
docker exec intellibooks-postgres pg_isready

# Check connection
docker exec -it intellibooks-postgres psql -U admin -d intellibooks
```

### Memory Issues

```bash
# Increase Docker memory limit
# Docker Desktop: Settings > Resources > Memory

# Prune unused resources
docker system prune -a
```
