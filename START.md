# Quick Start - Run All Services

## One Command to Run Everything

```bash
docker compose -f docker-compose.cloudrun.yml up --build
```

That's it! This will:
1. ✅ Build all 8 service images
2. ✅ Start all containers
3. ✅ Make everything accessible

## Access Your Website

After the command completes, open:
- **Main Website**: http://localhost:3000

## Stop Everything

Press `Ctrl+C` or run:
```bash
docker compose -f docker-compose.cloudrun.yml down
```

## Run in Background

```bash
docker compose -f docker-compose.cloudrun.yml up -d --build
```

## View Logs

```bash
# All services
docker compose -f docker-compose.cloudrun.yml logs -f

# Specific service
docker compose -f docker-compose.cloudrun.yml logs -f ui
```

## Check Status

```bash
docker compose -f docker-compose.cloudrun.yml ps
```

---

**Note**: If you get "docker compose" not found, use `docker-compose` (with hyphen) instead.

