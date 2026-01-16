# Intellibooks Studio - Complete Setup Guide

## Overview

This guide covers setting up the project for both **local development** and **server deployment** with matching configurations.

---

## Environment Files Structure

```
Project Root/
├── .env                                    # Root environment (local or server)
├── apps/ui/.env                            # Frontend environment (local or server)
├── apps/ui/.env.local                      # Frontend local overrides (git-ignored)
└── services/[service-name]/.env            # Service-specific overrides (optional)
```

---

## Setup Instructions

### For Local Development

#### 1. Copy Local Environment Files

```bash
# From project root
cp .env.local-root .env
cp .env.local-ui apps/ui/.env
```

#### 2. Verify Configuration

**Root `.env` should have**:
- `NEXT_PUBLIC_API_URL=http://localhost:8001/api`
- `NEXT_PUBLIC_WEBSOCKET_URL=ws://localhost:8004`
- `DEEPGRAM_API_KEY=712436248343ab4f79f04c9e8e1816ac78beccce`

**Frontend `apps/ui/.env` should have**:
- `NEXT_PUBLIC_API_URL=http://localhost:8001/api`
- `NEXT_PUBLIC_WEBSOCKET_URL=ws://localhost:8004`
- **NO DEEPGRAM_API_KEY** (security: only in backend)

#### 3. Start Services Locally

```bash
# Terminal 1 - Backend services
pnpm dev:backend

# Terminal 2 - Frontend
pnpm dev:ui

# Terminal 3 - MCP services (optional)
pnpm mcp:all
```

#### 4. Access Local Application

- Frontend: `http://localhost:3000`
- WebSocket: `ws://localhost:8004`
- Daily Briefing API: `http://localhost:8008`

---

### For Server Deployment

#### 1. Update Server Environment Files

**On the server** (`ssh vaibhavsrivastavajaiinfoway@studio.intellibooks.ai`):

```bash
cd /home/Lenovo/IntelliBooksStudio

# Backup existing files
cp .env .env.backup
cp apps/ui/.env apps/ui/.env.backup

# Method 1: Edit directly
nano .env
nano apps/ui/.env

# Method 2: Copy from templates (if you upload .env.server-* files)
cp .env.server-root .env
cp .env.server-ui apps/ui/.env
```

#### 2. Verify Server Configuration

**Root `.env` should have**:
- `NEXT_PUBLIC_API_URL=https://studio.intellibooks.ai/api`
- `NEXT_PUBLIC_WEBSOCKET_URL=wss://studio.intellibooks.ai`
- `DEEPGRAM_API_KEY=712436248343ab4f79f04c9e8e1816ac78beccce`

**Frontend `apps/ui/.env` should have**:
- All URLs using `https://studio.intellibooks.ai`
- WebSocket using `wss://studio.intellibooks.ai`
- **NO DEEPGRAM_API_KEY**

#### 3. Restart Server Services

```bash
cd /home/Lenovo/IntelliBooksStudio

# Kill existing processes
pkill -f pnpm

# Wait a moment
sleep 3

# Start backend services in background
nohup pnpm dev:backend > logs/backend.log 2>&1 &

# Start frontend in background
nohup pnpm dev:ui > logs/ui.log 2>&1 &

# Check services are running
netstat -tlnp | grep -E ':(3000|8008|8004)'
```

#### 4. Access Production Application

- Frontend: `https://studio.intellibooks.ai`
- WebSocket: `wss://studio.intellibooks.ai`
- Daily Briefing API: `https://studio.intellibooks.ai/daily/api`

---

## Key Configuration Differences

| Configuration | Local | Server |
|---------------|-------|--------|
| **Base URL** | `http://localhost` | `https://studio.intellibooks.ai` |
| **WebSocket** | `ws://localhost:8004` | `wss://studio.intellibooks.ai` |
| **SSL** | No | Yes (Let's Encrypt) |
| **Deepgram Key Location** | Root `.env` only | Root `.env` only |
| **Frontend API Key** | ❌ Never | ❌ Never |

---

## Security Best Practices

### ✅ Correct Setup

```bash
# Root .env (BACKEND) - ✅ API keys here
DEEPGRAM_API_KEY=712436248343ab4f79f04c9e8e1816ac78beccce
OPENROUTER_API_KEY=sk-or-v1-...

# apps/ui/.env (FRONTEND) - ✅ NO API keys
NEXT_PUBLIC_API_URL=https://studio.intellibooks.ai/api
NEXT_PUBLIC_WEBSOCKET_URL=wss://studio.intellibooks.ai
```

### ❌ Incorrect Setup

```bash
# apps/ui/.env (FRONTEND) - ❌ NEVER do this
DEEPGRAM_API_KEY=712436248343ab4f79f04c9e8e1816ac78beccce  # Exposed in browser!
```

**Why?** Frontend environment variables are bundled into JavaScript and exposed in the browser. API keys should only be in backend services.

---

## Transcription Service

### How It Works

1. **User records audio** in ChatPanel
2. **Frontend sends audio** to `/api/transcription/transcribe`
3. **WebSocket service (port 8004)** receives request
4. **GeminiTranscriptionAgent** processes audio:
   - Converts WebM → WAV if needed
   - Calls Deepgram API with backend API key
   - Returns transcribed text
5. **Frontend receives** transcription and displays

### Troubleshooting Transcription

If transcription returns empty text:

```bash
# On server, check WebSocket service logs
ps aux | grep 8004
tail -f logs/backend.log | grep -i deepgram

# Test Deepgram API directly
curl -X POST "https://api.deepgram.com/v1/listen" \
  -H "Authorization: Token 712436248343ab4f79f04c9e8e1816ac78beccce" \
  -H "Content-Type: audio/wav" \
  --data-binary @test-audio.wav
```

**Common Issues**:
- ❌ Deepgram API key not set in root `.env`
- ❌ WebSocket service not running (port 8004 down)
- ❌ Audio format not supported (use WAV or WebM)
- ❌ Audio file too large (max 100MB)

---

## Port Reference

| Service | Port | Local | Production |
|---------|------|-------|------------|
| Frontend (Next.js) | 3000 | ✅ | ✅ |
| Agents Service | 8001 | ✅ | ✅ |
| RAG Service | 8002 | ✅ | ✅ |
| WebSocket Service | 8004 | ✅ | ✅ |
| MCP Gateway | 8005 | ✅ | ✅ |
| Context Aggregator | 8006 | ✅ | ✅ |
| Agent Factory | 8007 | ✅ | ✅ |
| Daily Briefing | 8008 | ✅ | ✅ |
| Communication | 8010 | ✅ | ✅ |
| Intelligence Engine | 8016 | ✅ | ✅ |
| Knowledge Graph | 8020 | ✅ | ✅ |
| PostgreSQL | 5432 | ✅ | ✅ |
| Redis | 6379 | ✅ | ✅ |
| Neo4j | 7687 | ✅ | ✅ |

---

## Git Workflow

### Local Development

```bash
# 1. Make changes locally
git status
git add .
git commit -m "Description of changes"

# 2. Push to remote
git push origin main
```

### Server Deployment

```bash
# SSH to server
ssh vaibhavsrivastavajaiinfoway@studio.intellibooks.ai

# Navigate to project
cd /home/Lenovo/IntelliBooksStudio

# Pull latest changes
git pull origin main

# Restart services
pkill -f pnpm
sleep 3
nohup pnpm dev:backend > logs/backend.log 2>&1 &
nohup pnpm dev:ui > logs/ui.log 2>&1 &
```

---

## Quick Commands Reference

### Check Services Status

```bash
# Check if services are running
netstat -tlnp | grep -E ':(3000|8008|8004)'

# Check specific service
lsof -i :8008

# Check all pnpm processes
ps aux | grep pnpm
```

### View Logs

```bash
# View backend logs
tail -f logs/backend.log

# View UI logs
tail -f logs/ui.log

# Search for errors
grep -i error logs/backend.log
```

### Restart Services

```bash
# Quick restart
pkill -f pnpm && sleep 3 && pnpm dev:backend && pnpm dev:ui

# With nohup (background)
pkill -f pnpm
sleep 3
nohup pnpm dev:backend > logs/backend.log 2>&1 &
nohup pnpm dev:ui > logs/ui.log 2>&1 &
```

---

## Environment Variables Checklist

### Root `.env` (Both Local & Server)

- [x] `DEEPGRAM_API_KEY` - **MUST be set**
- [x] `OPENROUTER_API_KEY`
- [x] `CLERK_SECRET_KEY`
- [x] `POSTGRES_*` variables
- [x] `NEXT_PUBLIC_API_URL` - Local: http, Server: https
- [x] `NEXT_PUBLIC_WEBSOCKET_URL` - Local: ws, Server: wss

### Frontend `apps/ui/.env` (Both Local & Server)

- [x] `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY`
- [x] `NEXT_PUBLIC_API_URL` - Matches root
- [x] `NEXT_PUBLIC_WEBSOCKET_URL` - Matches root
- [x] **NO API KEYS** - Security critical!

---

## Testing Checklist

### After Setup (Local or Server)

- [ ] Frontend loads: http://localhost:3000 or https://studio.intellibooks.ai
- [ ] Can sign in with Clerk
- [ ] WebSocket connects (check browser console)
- [ ] Can chat with AI
- [ ] Audio recording works
- [ ] Audio transcription returns text (not empty)
- [ ] Daily Briefing shows data
- [ ] No console errors

### Test Transcription Specifically

1. Click microphone icon in chat
2. Record 3-5 seconds of audio
3. Click stop
4. Check browser console for errors
5. Verify transcribed text appears in chat input

**If empty transcription**:
- Check backend logs for Deepgram errors
- Verify `DEEPGRAM_API_KEY` is set in root `.env`
- Verify WebSocket service is running on port 8004

---

## Files Created

This setup guide references these environment template files:

- `.env.local-root` - Template for local development (root)
- `.env.local-ui` - Template for local development (frontend)
- `.env.server-root` - Template for server deployment (root)
- `.env.server-ui` - Template for server deployment (frontend)

Copy the appropriate files to `.env` when setting up your environment.

---

## Need Help?

1. Check logs: `tail -f logs/backend.log`
2. Verify services: `netstat -tlnp | grep 8008`
3. Test API directly: `curl http://localhost:8008/api/activities`
4. Check environment: `printenv | grep DEEPGRAM`

---

**Last Updated**: 2026-01-16
**Version**: 1.0
