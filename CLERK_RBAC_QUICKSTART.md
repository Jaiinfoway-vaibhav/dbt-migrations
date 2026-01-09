# Clerk RBAC Quick Start Guide

## What Changed?

Your intelligence system now **automatically detects user roles from Clerk** and shows personalized views. No more manual role selection!

## Quick Test (5 minutes)

### 1. Verify Clerk Metadata is Set

You should have already added metadata to your test users:

| User | Email | Role | Team |
|------|-------|------|------|
| Raguvendra | raghvendra.pandey@... | `leadership` | `org_leadership` |
| Vishal | vishal.kumar2@... | `manager` | `team_engineering` |
| Vaibhav | vaibhav.srivastava@... | `manager` | `team_product` |
| Abhishek | abhishek.kumar@... | `ic` | `team_engineering` |

### 2. Start the Services

```bash
# Terminal 1: Start all services
pnpm dev:all

# Wait for all services to start, especially:
# - knowledge-graph on port 8020
# - daily-briefing on port 8008
# - UI on port 3000
```

### 3. Generate Fresh Data (if needed)

First, fix the Cypher syntax errors (already done ✅), then:

```bash
# Navigate to the UI
http://localhost:3000/dashboard

# Click "Generate Fresh Data" button
# Wait for success message
# Check logs for "✓ Knowledge graph ingestion complete"
```

### 4. Test Each Role

#### Test 1: IC View (Abhishek)
```
1. Sign out if signed in
2. Sign in as: abhishek.kumar@jaiinfoway.com
3. Navigate to: http://localhost:3000/intelligence
4. You should see:
   ✅ "Individual Contributor Dashboard" header
   ✅ Badge showing "IC View"
   ✅ Three tabs: Priorities, Dependencies, Network
   ✅ Personal tasks and collaborators
   ✅ "Managed by Clerk" badge on role display
   ❌ NO team capacity or project health tabs
```

#### Test 2: Manager View (Vishal)
```
1. Sign out
2. Sign in as: vishal.kumar2@jaiinfoway.com
3. Navigate to: http://localhost:3000/intelligence
4. You should see:
   ✅ "Team Manager Dashboard" header
   ✅ Badge showing "Manager View"
   ✅ Team ID badge: "team_engineering"
   ✅ Three tabs: Team Capacity, Blockers, Project Health
   ✅ Team member workload and blocked tasks
   ❌ NO portfolio or cross-project dependencies
```

#### Test 3: Leadership View (Raguvendra)
```
1. Sign out
2. Sign in as: raghvendra.pandey@jaiinfoway.com
3. Navigate to: http://localhost:3000/intelligence
4. You should see:
   ✅ "Executive Leadership Dashboard" header
   ✅ Badge showing "Leadership View"
   ✅ Three tabs: Portfolio, Dependencies, Bottlenecks
   ✅ Summary cards: Total Projects, Healthy, At Risk, Critical
   ✅ All projects across organization
   ✅ Cross-project dependencies
```

### 5. Verify Role Auto-Detection

Open browser console (F12) and run:

```javascript
// Check localStorage or session for role
// Should NOT find any manual role selection

// The role comes from Clerk JWT token automatically!
```

## Expected Behavior

### ✅ What Should Work

1. **Automatic Role Detection**
   - Role displayed matches Clerk metadata
   - No dropdown to change role
   - "Managed by Clerk" badge visible

2. **Role-Specific Views**
   - IC sees personal tasks
   - Manager sees team data (scoped to their team)
   - Leadership sees org-wide portfolio

3. **Team Scoping (Managers)**
   - Vishal (team_engineering) sees only engineering team
   - Vaibhav (team_product) sees only product team
   - They don't see each other's teams

4. **Read-Only Role Display**
   - Role card shows current role
   - No ability to change role in UI
   - Instructions to contact admin

### ❌ What Won't Work Yet

1. **Backend JWT Verification**
   - Backend doesn't verify Clerk JWT yet
   - Role is trusted from frontend (not secure for production)
   - Need to add JWT verification to Python services

2. **Permission-Based Features**
   - All features visible to all users
   - Need to add permission checks
   - E.g., "Edit Team" only for managers

## Troubleshooting

### Problem: Shows default IC role for everyone

**Cause:** Clerk metadata not set or incorrect format

**Solution:**
1. Go to Clerk Dashboard → Users
2. Click on user
3. Check "Public metadata" section
4. Should see: `{ "role": "manager", ... }`
5. If missing, add it
6. Log out and back in

### Problem: Shows wrong team data

**Cause:** `team_id` in Clerk doesn't match Neo4j team IDs

**Solution:**
1. Check Clerk metadata: `"team_id": "team_engineering"`
2. Check Neo4j teams: `MATCH (t:Team) RETURN t.id`
3. They must match exactly (case-sensitive)

### Problem: No data shown in any view

**Cause:** Knowledge graph is empty

**Solution:**
1. Navigate to `/dashboard`
2. Click "Generate Fresh Data"
3. Wait for completion
4. Check logs for "✓ Knowledge graph ingestion complete"
5. Refresh `/intelligence` page

### Problem: "Managed by Clerk" badge not showing

**Cause:** Using old `RoleSelector` instead of `RoleDisplay`

**Solution:**
1. Component should use `RoleDisplay` not `RoleSelector`
2. Check code uses `source="clerk"` prop
3. Already fixed in `ActionableMyDay.tsx` ✅

## Files You Can Inspect

### Check Role Hook
```typescript
// apps/ui/app/lib/hooks/use-user-role.ts
import { useUserRole } from '@/lib/hooks/use-user-role';

const { role, teamId, userId, email, metadata } = useUserRole();
console.log('My role:', role);
console.log('My team:', teamId);
console.log('Full metadata:', metadata);
```

### Check Role Display
```typescript
// apps/ui/app/components/intelligence/RoleDisplay.tsx
// Read-only component showing Clerk-managed role
```

### Check Intelligence Page
```typescript
// apps/ui/app/intelligence/page.tsx
// Dedicated page at /intelligence
```

### Check ActionableMyDay Integration
```typescript
// apps/ui/app/components/intelligence/ActionableMyDay.tsx
// Line 53: const { role: userRole, teamId: clerkTeamId } = useUserRole();
// Line 1773-1777: <RoleDisplay> instead of <RoleSelector>
```

## Next Steps

After verifying basic functionality:

### 1. Backend JWT Verification (Security)
Add Clerk JWT verification to Python services:

```python
# Install: pip install pyclerk
from clerk import verify_token

@app.middleware("http")
async def verify_clerk_token(request: Request, call_next):
    token = request.headers.get("Authorization")
    claims = verify_token(token)
    request.state.user_role = claims["public_metadata"]["role"]
    return await call_next(request)
```

### 2. Role-Based Navigation
Show different menu items per role:

```typescript
const { role } = useUserRole();
const navigation = role === 'Leadership'
  ? [...leadershipNav]
  : role === 'Manager'
  ? [...managerNav]
  : [...icNav];
```

### 3. Permission Checks
Add permission-based feature flags:

```typescript
import { getRoleConfig } from '@/lib/hooks/use-user-role';

const { role } = useUserRole();
const config = getRoleConfig(role);

if (config.permissions.includes('manage_team')) {
  // Show team management UI
}
```

### 4. Audit Logging
Track who accessed what:

```typescript
const { role, userId } = useUserRole();

await logAccess({
  userId,
  role,
  action: 'viewed_intelligence_brief',
  timestamp: new Date(),
});
```

## Summary

**Before:** Manual role selection, user could see any role's view
**After:** Automatic role detection from Clerk, personalized experience

**Key Components:**
1. ✅ `useUserRole` hook - extracts role from Clerk
2. ✅ `RoleDisplay` - read-only role indicator
3. ✅ `RoleAwareIntelligence` - auto role-aware component
4. ✅ `/intelligence` page - dedicated dashboard
5. ✅ Updated `ActionableMyDay` - uses Clerk roles

**Test Users Ready:**
- Abhishek → IC view
- Vishal → Manager view (engineering)
- Vaibhav → Manager view (product)
- Raguvendra → Leadership view

**Go test it now! 🚀**

Navigate to: http://localhost:3000/intelligence
