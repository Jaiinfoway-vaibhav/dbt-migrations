# Intelligence Dashboard - Quick Start Guide

## 🚀 Getting Started in 3 Steps

### Step 1: Populate Dashboard Data
```cmd
cd scripts
populate_dashboard_data.bat demo@intellibooks.com
```
*(Replace with your actual Clerk email)*

### Step 2: Open Dashboard
```
http://localhost:3001/dashboard
```

### Step 3: Sign In
- Use Clerk authentication
- Use the same email from Step 1

---

## ✅ What You'll See

### 1. Activity Timeline
Line chart showing your activities over the last 7 days:
- 📧 Emails (blue)
- 💬 Messages (green)
- ✅ Tasks (orange)
- 📅 Meetings (red)
- 📄 Documents (purple)

### 2. Source Breakdown
Pie chart showing distribution across:
- Gmail
- Slack
- ClickUp
- Zoom
- Zoho

### 3. Task Board
Kanban board with 3 columns:
- **To Do** - Pending tasks
- **In Progress** - Active work
- **Done** - Completed tasks

### 4. People Heatmap
Collaboration network visualization (requires Neo4j for full functionality)

---

## 🔄 Refresh Data

### Add More Test Data:
```cmd
cd scripts
populate_dashboard_data.bat YOUR-EMAIL@example.com
```
*(Run again to add another 50 activities)*

### Collect Real MCP Data:
```bash
curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=YOUR-EMAIL@example.com&hours=168"
```

---

## 📊 Current Data Status

✅ **99 activities** in database:
- 28 messages
- 21 emails
- 21 documents
- 18 meetings
- 11 tasks

✅ **Sources**: Gmail, Slack, ClickUp, Zoom, Zoho

✅ **Time range**: Last 7 days

---

## 🛠️ Services Required

Make sure these are running:

1. **PostgreSQL** (port 5432)
   ```bash
   docker-compose up -d postgres
   ```

2. **Daily Briefing Service** (port 8008)
   ```bash
   cd services/daily-briefing
   uvicorn src.main:app --port 8008 --reload
   ```

3. **UI Service** (port 3001)
   ```bash
   cd apps/ui
   pnpm dev
   ```

---

## 📝 Useful Commands

### Check Service Health:
```bash
curl http://localhost:8008/health
```

### View Your Data:
```bash
curl "http://localhost:8008/api/stats?user_id=YOUR-EMAIL@example.com&days=7"
```

### See All Activities:
```bash
curl "http://localhost:8008/api/activities?user_id=YOUR-EMAIL@example.com&hours=168&limit=10"
```

---

## 🎯 Dashboard Features

- **Time Range Toggle**: Switch between 7 days / 30 days
- **Refresh Button**: Reload data without page refresh
- **Responsive Design**: Works on desktop, tablet, and mobile
- **Real-time Updates**: Data reflects latest activities

---

## 📚 More Information

- **Complete Setup**: See `DASHBOARD_COMPLETE.md`
- **Detailed Guide**: See `DASHBOARD_SETUP.md`
- **Architecture**: See plan file in `.claude/plans/`

---

## 🎉 You're All Set!

Your Intelligence Dashboard is ready to use at:

**http://localhost:3001/dashboard**

Sign in and explore your activity data!
