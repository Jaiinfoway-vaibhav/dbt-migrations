# Intellibooks Studio - Deployment URLs

This document lists all accessible services and their URLs after deployment.

## Main Application Services

### Primary Application
- **URL**: http://35.209.138.158/
- **Port**: 3000 (proxied through nginx)
- **Description**: Main Next.js UI for Intellibooks Studio
- **Status**: ✅ Running via PM2 (frontend)

### Documentation
- **URL**: http://35.209.138.158/docs/
- **Port**: 3033 (proxied through nginx)
- **Description**: Docusaurus documentation site
- **Status**: ✅ Running via PM2 (docs)

## Backend Services

### WebSocket Server
- **Internal Port**: 8004
- **Description**: Real-time WebSocket communication, sessions, and notifications
- **Status**: ✅ Running via PM2 (backend)
- **Nginx Routes**: `/ws`, `/api/sessions`, `/api/notifications`

### Backend APIs
All backend Python services are running via PM2 under the "backend" process:

| Service | Port | Nginx Route | Description |
|---------|------|-------------|-------------|
| Agents Service | 8001 | `/agents/api` | Agent management and execution |
| RAG Service | 8002 | `/rag/api` | Retrieval-Augmented Generation |
| WebSocket Service | 8004 | `/ws`, `/api/*` | WebSocket, sessions, notifications |
| MCP Gateway | 8005 | `/mcp/api` | Model Context Protocol gateway |
| Context Aggregator | 8006 | - | Context aggregation (internal) |
| Agent Factory | 8007 | `/factory/api` | Agent creation and tools |
| Daily Briefing | 8008 | `/daily/api` | Daily briefings and activities |
| Communication Service | 8009 | - | Communication (internal) |
| Intelligence Engine | 8016 | `/intelligence/api` | Intelligence and insights |
| Knowledge Graph | 8020 | `/kg/api`, `/graph/api` | Knowledge graph management |

## Infrastructure Services

### PostgreSQL Database
- **URL**: Direct access not exposed (internal only)
- **Port**: 5432
- **Connection String**: `postgresql://admin:devpassword123@localhost:5432/intellibooks`
- **Status**: ✅ Running via Docker

### Redis Cache
- **Port**: 6379 (internal only)
- **Status**: ✅ Running via Docker

### Neo4j Graph Database
- **Browser URL**: http://35.209.138.158:7474/browser/
- **Bolt URL**: bolt://35.209.138.158:7687
- **Username**: neo4j
- **Password**: devpassword123
- **Status**: ✅ Running via Docker
- **Note**: Access directly on port 7474 (not proxied through nginx)

### Phoenix Observability
- **URL**: http://35.209.138.158:6006/
- **Port**: 6006
- **Description**: AI observability and tracing platform
- **Status**: ✅ Running via Docker
- **Note**: Access directly on port 6006 for full functionality

### MLflow Model Tracking
- **URL**: http://35.209.138.158/mlflow
- **Port**: 5000 (proxied through nginx)
- **Description**: ML model versioning and tracking
- **Status**: ✅ Running via Docker

### RabbitMQ Management
- **URL**: http://35.209.138.158:15672/
- **Port**: 15672
- **AMQP Port**: 5672
- **Username**: admin
- **Password**: devpassword123
- **Status**: ✅ Running via Docker
- **Note**: Access directly on port 15672 for full functionality

### Ray Dashboard (if enabled)
- **URL**: http://35.209.138.158/ray
- **Port**: 8265 (proxied through nginx)
- **Description**: Distributed computing dashboard
- **Status**: Currently not running (can be enabled if needed)

## MCP Services

MCP (Model Context Protocol) services are running via PM2 under the "mcp" process:
- Gmail MCP Server
- GitHub MCP Server

## Service Management

### PM2 Process Manager
All Node.js and Python services are managed by PM2:

```bash
# View all running services
pm2 list

# View logs for a specific service
pm2 logs backend
pm2 logs frontend
pm2 logs docs
pm2 logs mcp

# Restart a service
pm2 restart backend

# Stop a service
pm2 stop backend

# Start a service
pm2 start backend
```

### Docker Containers
Infrastructure services are managed via Docker Compose:

```bash
# Navigate to docker directory
cd /home/Lenovo/IntelliBooksStudio/infrastructure/docker

# View running containers
docker ps

# View all services status
docker compose ps

# Stop all services
docker compose down

# Start all services
docker compose up -d

# View logs
docker compose logs -f

# Restart a specific service
docker compose restart neo4j
```

## Firewall Ports

The following ports need to be open in your firewall:

### External Access (via nginx on port 80)
- Port 80: HTTP (nginx reverse proxy)

### Direct Access Ports
- Port 6006: Phoenix (observability)
- Port 7474: Neo4j Browser (graph database UI)

### Internal Ports (localhost only)
- Port 3000: Frontend (Next.js)
- Port 3033: Documentation (Docusaurus)
- Port 5000: MLflow
- Port 5432: PostgreSQL
- Port 5672: RabbitMQ (AMQP)
- Port 6379: Redis
- Port 7687: Neo4j Bolt protocol
- Port 8001-8010: Backend Python services
- Port 15672: RabbitMQ Management

## Quick Access Links

### User Interfaces
- 🏠 [Main Application](http://35.209.138.158/)
- 📚 [Documentation](http://35.209.138.158/docs/)
- 🔍 [Phoenix Observability](http://35.209.138.158:6006/)
- 🗄️ [Neo4j Browser](http://35.209.138.158:7474/browser/)
- 📊 [MLflow](http://35.209.138.158/mlflow)
- 🐰 [RabbitMQ Management](http://35.209.138.158:15672/)

## Health Checks

### Check Service Status
```bash
# PM2 services
pm2 status

# Docker services
docker ps

# Check specific ports
ss -tlnp | grep 3000  # Frontend
ss -tlnp | grep 3033  # Docs
ss -tlnp | grep 6006  # Phoenix
ss -tlnp | grep 7474  # Neo4j Browser
```

### Test Endpoints
```bash
# Main UI
curl -I http://35.209.138.158/

# Docs
curl -I http://35.209.138.158/docs/

# Phoenix
curl -I http://35.209.138.158:6006/

# Neo4j Browser
curl -I http://35.209.138.158:7474/browser/
```

## Troubleshooting

### Service Not Responding
1. Check PM2 status: `pm2 list`
2. Check logs: `pm2 logs <service-name>`
3. Restart service: `pm2 restart <service-name>`

### Docker Container Issues
1. Check container status: `docker ps -a`
2. Check logs: `docker logs <container-name>`
3. Restart container: `docker restart <container-name>`

### Port Already in Use
1. Find process using port: `ss -tlnp | grep <port>`
2. Stop the process or change the port configuration

### Nginx Issues
1. Test configuration: `sudo nginx -t`
2. Check nginx logs: `sudo tail -f /var/log/nginx/error.log`
3. Reload nginx: `sudo systemctl reload nginx`

## Auto-Restart Configuration

All services are configured to restart automatically:

- **PM2 Services**: Auto-restart on failure and system reboot (configured via `pm2 startup`)
- **Docker Services**: Restart policy set to `unless-stopped` in docker-compose.yml

## Backup and Maintenance

### Database Backups
```bash
# PostgreSQL backup
docker exec intellibooks-postgres pg_dump -U admin intellibooks > backup.sql

# Neo4j backup
docker exec intellibooks-neo4j neo4j-admin backup
```

### Log Rotation
PM2 automatically rotates logs. To manually clear logs:
```bash
pm2 flush
```

## Support

For issues or questions, check the logs first:
```bash
# PM2 logs
pm2 logs --lines 100

# Docker logs
docker compose logs --tail=100

# Nginx logs
sudo tail -100 /var/log/nginx/error.log
```
