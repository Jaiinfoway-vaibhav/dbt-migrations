# How to Trigger Data Collection for Analytics Dashboard

## Problem
The analytics dashboard is empty because the database was recreated fresh during the PostgreSQL fix. All previous data was cleared.

## Solution: Trigger Daily Briefing Collection

The daily-briefing service (port 8008) collects data from all your connected services via Nango and stores it in the database for analytics.

### Step 1: Get Your Clerk User ID

1. **Option A - From UI**:
   - Open the UI at http://localhost:3001
   - Sign in with Clerk
   - Open browser DevTools → Console
   - Type: `localStorage.getItem('clerk-user')`
   - Copy the `id` field

2. **Option B - Use a test user ID**:
   - For testing, you can use: `user_test123`

### Step 2: Trigger Data Collection

**Using curl (recommended):**
```bash
# Collect last 24 hours of data
curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=YOUR_CLERK_USER_ID&hours=24"

# Collect last 7 days of data (for more analytics)
curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=YOUR_CLERK_USER_ID&hours=168"
```

**Using browser:**
```
http://localhost:8008/api/daily-briefing/generate?user_id=YOUR_CLERK_USER_ID&hours=24
```

Replace `YOUR_CLERK_USER_ID` with your actual Clerk user ID from the UI.

### Step 3: What Gets Collected

The daily-briefing service will:

1. **Connect to Nango** → Pull OAuth data from:
   - Gmail (emails)
   - Zoho Mail (emails)
   - Slack (messages, channels)
   - Microsoft Teams (chats)
   - ClickUp (tasks)
   - GitHub (issues, PRs, commits)
   - Zoom (meetings)
   - Google Drive (files)
   - Notion (pages)

2. **Normalize Activities** → Store in `activity_stream` table:
   - emails, messages, tasks, meetings, documents
   - With metadata: timestamp, source, category, priority

3. **Extract Entities** → Store in `entities` table:
   - People (with emails, roles)
   - Projects
   - Clients
   - Topics

4. **Detect Correlations** → Find relationships between activities

5. **Generate Insights** → Store in `insights` table:
   - Priority insights
   - Risk alerts
   - Opportunity detection
   - Pattern analysis

6. **Build Knowledge Graph** → Store in Neo4j:
   - Entity relationships
   - Collaboration networks
   - Document connections

7. **Create Daily Briefing** → Store in `daily_briefings` table:
   - Summary statistics
   - Activity counts by type
   - Time range metadata

### Step 4: Verify Data

After triggering (may take 1-2 minutes):

```bash
# Check activity count
docker exec intellibooks-postgres psql -U admin -d intellibooks -c "SELECT COUNT(*) FROM activity_stream;"

# Check entities
docker exec intellibooks-postgres psql -U admin -d intellibooks -c "SELECT COUNT(*) FROM entities;"

# Check insights
docker exec intellibooks-postgres psql -U admin -d intellibooks -c "SELECT COUNT(*) FROM insights;"

# Check daily briefings
docker exec intellibooks-postgres psql -U admin -d intellibooks -c "SELECT * FROM daily_briefings;"
```

### Step 5: Refresh Analytics Dashboard

Once data is collected:
1. Go to UI → Dashboard → Analytics
2. Refresh the page
3. You should see:
   - Activity timeline
   - Entity breakdown
   - Insights panel
   - Knowledge graph visualization

## Troubleshooting

### Issue: "No activities found"
**Cause**: No connected integrations in Nango, or no activity in the time range.

**Solution**:
1. Check Nango connections: http://localhost:3001/settings/integrations
2. Make sure you've connected at least one service (Gmail, Slack, etc.)
3. Try increasing hours: `&hours=168` (7 days) or `&hours=720` (30 days)

### Issue: "Nango API error"
**Cause**: Invalid Nango secret key or connection not authorized.

**Solution**:
1. Check `.env` file has correct `NANGO_SECRET_KEY`
2. Re-connect services in Nango dashboard
3. Verify Nango is working: `curl https://api.nango.dev/config -H "Authorization: Bearer YOUR_NANGO_SECRET_KEY"`

### Issue: "Service not responding"
**Cause**: daily-briefing service not running.

**Solution**:
```bash
# Check service status
curl http://localhost:8008/health

# If not running, start it
pnpm dev:daily-briefing
```

## Automated Daily Collection

To automate this daily at 9 AM, the service has a built-in scheduler. But you need to:

1. Keep the daily-briefing service running
2. Or use Cloud Scheduler in production (see DEPLOYMENT_PLAN.md)

For now, trigger manually when you want to see analytics data.

## Quick Test Command

```bash
# One-liner to trigger and verify
curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=user_test123&hours=168" && sleep 10 && docker exec intellibooks-postgres psql -U admin -d intellibooks -c "SELECT COUNT(*) as total_activities FROM activity_stream;"
```

---

**Note**: Since the database was just recreated, you'll need to:
1. Have at least one service connected via Nango (Gmail, Slack, etc.)
2. Have activity in that service within the time range (e.g., last 24 hours)
3. Trigger the collection with the command above

If you haven't connected any services yet, go to http://localhost:3001/settings/integrations first!
