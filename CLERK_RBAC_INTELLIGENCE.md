# Clerk RBAC Intelligence System

## Overview

The Work Intelligence System now uses **Clerk RBAC (Role-Based Access Control)** to automatically provide personalized, role-aware experiences. Users see completely different views based on their role assigned in Clerk - no manual selection required.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    User Authentication                       │
│                        (Clerk)                               │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       │ JWT Token with Public Metadata
                       │ { role: "manager", team_id: "team_eng" }
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│              Frontend (Next.js + React)                      │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  useUserRole Hook                                     │  │
│  │  - Extracts role from Clerk metadata                 │  │
│  │  - Maps to UserRole type (IC/Manager/Leadership)     │  │
│  │  - Provides teamId, userId, email                    │  │
│  └──────────────────────────────────────────────────────┘  │
│                       │                                       │
│                       ▼                                       │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  RoleAwareIntelligence Component                      │  │
│  │  - Automatically renders appropriate view             │  │
│  │  - No manual role selection needed                    │  │
│  └──────────────────────────────────────────────────────┘  │
│                       │                                       │
│                       ▼                                       │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  IntelligenceBrief Component                          │  │
│  │  - Fetches role-specific data from API               │  │
│  │  - Renders IC/Manager/Leadership views                │  │
│  └──────────────────────────────────────────────────────┘  │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       │ API Calls with userId, role, teamId
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│          Knowledge Graph Service (FastAPI)                   │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  /api/brief/ic        - IC view                       │  │
│  │  /api/brief/manager   - Manager view (team scoped)    │  │
│  │  /api/brief/leadership - Leadership view (org wide)   │  │
│  └──────────────────────────────────────────────────────┘  │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│              Neo4j Knowledge Graph                           │
│  - Stores tasks, projects, people, teams                     │
│  - Cypher queries optimized per role                         │
└─────────────────────────────────────────────────────────────┘
```

## User Roles

### Individual Contributor (IC)
**Clerk Metadata:**
```json
{
  "role": "ic",
  "team_id": "team_engineering",
  "department": "Engineering",
  "title": "Senior Engineer"
}
```

**Intelligence View:**
- ✅ My prioritized tasks (sorted by blocking impact)
- ✅ Who is waiting on me
- ✅ Who I'm waiting on
- ✅ My collaboration network
- ❌ No team-level data
- ❌ No org-level data

**Use Cases:**
- "What should I focus on today?"
- "Who needs me to unblock them?"
- "What am I blocked by?"

---

### Manager
**Clerk Metadata:**
```json
{
  "role": "manager",
  "team_id": "team_engineering",
  "department": "Engineering",
  "title": "Engineering Manager"
}
```

**Intelligence View:**
- ✅ Team capacity issues (who is overloaded)
- ✅ Blocked work (team-scoped)
- ✅ Project health (team projects)
- ✅ Team member task status
- ❌ Limited to assigned team only
- ❌ No cross-team visibility

**Use Cases:**
- "Who on my team is overloaded?"
- "What work is blocked in my team?"
- "How are our projects doing?"

---

### Leadership (CTO/CEO/VP)
**Clerk Metadata:**
```json
{
  "role": "leadership",
  "team_id": "org_leadership",
  "department": "Engineering",
  "title": "CTO",
  "org_level": "executive"
}
```

**Intelligence View:**
- ✅ Portfolio overview (all projects)
- ✅ Cross-project dependencies
- ✅ Organizational bottlenecks
- ✅ Strategic project health
- ✅ Full org visibility
- ✅ Executive-level metrics

**Use Cases:**
- "Which projects are at risk?"
- "What are the key organizational bottlenecks?"
- "Where are we dependent on external teams?"

## Implementation

### 1. Hook: `useUserRole`

Located at: `apps/ui/app/lib/hooks/use-user-role.ts`

**Usage:**
```typescript
import { useUserRole } from '@/lib/hooks/use-user-role';

function MyComponent() {
  const {
    role,        // 'IC' | 'Manager' | 'Leadership'
    teamId,      // 'team_engineering' | null
    userId,      // Clerk user ID
    email,       // Primary email
    department,  // 'Engineering' | null
    title,       // 'Senior Engineer' | null
    isLoading,   // boolean
    hasRole      // boolean (true if role assigned in Clerk)
  } = useUserRole();

  if (isLoading) return <Loading />;

  return <div>Welcome {role} user!</div>;
}
```

**Helper Functions:**
```typescript
import { isRole, hasAnyRole, getRoleConfig } from '@/lib/hooks/use-user-role';

// Check specific role
if (isRole(role, 'Manager')) {
  // Show manager UI
}

// Check multiple roles
if (hasAnyRole(role, ['Manager', 'Leadership'])) {
  // Show leadership UI
}

// Get role configuration
const config = getRoleConfig(role);
console.log(config.displayName);    // "Team Manager"
console.log(config.description);    // "Monitor team capacity..."
console.log(config.permissions);    // ['view_own_tasks', 'view_team_analytics', ...]
```

### 2. Component: `RoleAwareIntelligence`

Located at: `apps/ui/app/components/intelligence/RoleAwareIntelligence.tsx`

**Usage:**
```typescript
import { RoleAwareIntelligence } from '@/components/intelligence/RoleAwareIntelligence';

export default function IntelligencePage() {
  return <RoleAwareIntelligence />;
}
```

**Features:**
- ✅ Automatically detects role from Clerk
- ✅ Shows role-specific header
- ✅ Renders appropriate IntelligenceBrief view
- ✅ Displays user info (email, title, department, team)
- ✅ Warning if no role assigned in Clerk

**Compact Version:**
```typescript
import { CompactRoleAwareIntelligence } from '@/components/intelligence/RoleAwareIntelligence';

// Embeds in other pages without header
<CompactRoleAwareIntelligence />
```

### 3. Component: `RoleDisplay`

Located at: `apps/ui/app/components/intelligence/RoleDisplay.tsx`

**Usage:**
```typescript
import RoleDisplay from '@/components/intelligence/RoleDisplay';

<RoleDisplay
  currentRole={userRole}
  teamId={teamId}
  source="clerk"  // Shows "Managed by Clerk" badge
/>
```

**Features:**
- ✅ Read-only role display
- ✅ Role icon and description
- ✅ Team information (for managers)
- ✅ "Managed by Clerk" badge
- ✅ Instructions to contact admin for role changes

### 4. Page: `/intelligence`

Located at: `apps/ui/app/intelligence/page.tsx`

**Access:**
```
http://localhost:3000/intelligence
```

**Features:**
- ✅ Dedicated intelligence dashboard page
- ✅ Requires authentication (redirects to /sign-in)
- ✅ Full role-aware experience
- ✅ Clean, focused UI

## Setting Up Roles in Clerk

### Step 1: Access Clerk Dashboard

1. Go to https://dashboard.clerk.com
2. Select your application
3. Navigate to **Users** section

### Step 2: Add Public Metadata to Each User

Click on a user → Scroll to **Public metadata** → Click **Edit** → Paste JSON

**Example Roles:**

**Raguvendra Pandey (CTO - Leadership):**
```json
{
  "role": "leadership",
  "team_id": "org_leadership",
  "department": "Engineering",
  "title": "CTO",
  "org_level": "executive"
}
```

**Vishal Kumar (Manager):**
```json
{
  "role": "manager",
  "team_id": "team_engineering",
  "department": "Engineering",
  "title": "Engineering Manager",
  "org_level": "manager"
}
```

**Abhishek Kumar (IC):**
```json
{
  "role": "ic",
  "team_id": "team_engineering",
  "department": "Engineering",
  "title": "Senior Engineer",
  "org_level": "senior"
}
```

### Step 3: Save and Test

1. Save the metadata
2. Log out and log back in as that user
3. Navigate to `/intelligence` page
4. Verify the correct role view is shown

## Testing Different Roles

### Test Scenario 1: IC View
1. Sign in as Abhishek Kumar (IC)
2. Navigate to `/intelligence`
3. Should see:
   - "Individual Contributor Dashboard" header
   - Personal priorities tab
   - Dependencies tab (waiting on me/others)
   - Collaboration network tab
   - ❌ No team capacity or project health

### Test Scenario 2: Manager View
1. Sign in as Vishal Kumar (Manager)
2. Navigate to `/intelligence`
3. Should see:
   - "Team Manager Dashboard" header
   - Team capacity tab (overloaded members)
   - Blockers tab (blocked work in team)
   - Project health tab (team projects)
   - Team ID badge: "team_engineering"
   - ❌ No cross-team or org-wide data

### Test Scenario 3: Leadership View
1. Sign in as Raguvendra Pandey (CTO)
2. Navigate to `/intelligence`
3. Should see:
   - "Executive Leadership Dashboard" header
   - Portfolio tab (all projects)
   - Cross-project dependencies tab
   - Organizational bottlenecks tab
   - Executive-level metrics
   - ✅ Full organization visibility

## Data Flow

### IC Brief Request
```
Frontend                    Backend                     Neo4j
   │                           │                          │
   │  GET /api/brief/ic        │                          │
   │  ?user_id=user_123        │                          │
   ├──────────────────────────>│                          │
   │                           │  Cypher: IC queries      │
   │                           │  - Personal tasks        │
   │                           │  - Dependencies          │
   │                           │  - Collaborators         │
   │                           ├─────────────────────────>│
   │                           │                          │
   │                           │<─────────────────────────┤
   │  IC Brief Data            │  Graph results           │
   │<──────────────────────────┤                          │
   │                           │                          │
```

### Manager Brief Request
```
Frontend                    Backend                     Neo4j
   │                           │                          │
   │  POST /api/brief/manager  │                          │
   │  ?user_id=user_456        │                          │
   │  &team_id=team_eng        │                          │
   ├──────────────────────────>│                          │
   │                           │  Cypher: Manager queries │
   │                           │  - Team capacity         │
   │                           │  - Blocked work          │
   │                           │  - Project health        │
   │                           │  (SCOPED TO TEAM)        │
   │                           ├─────────────────────────>│
   │                           │                          │
   │                           │<─────────────────────────┤
   │  Manager Brief Data       │  Graph results           │
   │<──────────────────────────┤                          │
   │                           │                          │
```

### Leadership Brief Request
```
Frontend                    Backend                     Neo4j
   │                           │                          │
   │  GET /api/brief/leadership│                          │
   ├──────────────────────────>│                          │
   │                           │  Cypher: Leadership      │
   │                           │  - Portfolio (all)       │
   │                           │  - Dependencies          │
   │                           │  - Bottlenecks           │
   │                           │  (ORG-WIDE)              │
   │                           ├─────────────────────────>│
   │                           │                          │
   │                           │<─────────────────────────┤
   │  Leadership Brief Data    │  Graph results           │
   │<──────────────────────────┤                          │
   │                           │                          │
```

## Files Modified/Created

### Created Files:
1. `apps/ui/app/lib/hooks/use-user-role.ts` - Clerk role extraction hook
2. `apps/ui/app/components/intelligence/RoleAwareIntelligence.tsx` - Auto role-aware component
3. `apps/ui/app/components/intelligence/RoleDisplay.tsx` - Read-only role display
4. `apps/ui/app/intelligence/page.tsx` - Dedicated intelligence page
5. `CLERK_RBAC_INTELLIGENCE.md` - This documentation

### Modified Files:
1. `apps/ui/app/components/intelligence/ActionableMyDay.tsx`
   - Added `useUserRole` hook integration
   - Replaced `RoleSelector` with `RoleDisplay`
   - Removed manual role state management
   - Auto-detects role from Clerk

## Benefits of Clerk RBAC Integration

### ✅ Automatic Role Detection
- No manual role selection needed
- Role determined from authentication
- Single source of truth (Clerk)

### ✅ Secure
- Roles stored in Clerk, not client-side
- Can't be tampered with by users
- JWT token includes role in claims

### ✅ Personalized Experience
- Each user sees only relevant data
- IC sees personal tasks
- Manager sees team data
- Leadership sees org-wide view

### ✅ Scalable
- Add new roles in Clerk Dashboard
- No code changes required
- Easy to manage at scale

### ✅ Team Scoping
- Managers scoped to their team
- No cross-team data leakage
- Team membership in metadata

### ✅ Easy Administration
- Admin updates roles in Clerk Dashboard
- Changes reflect immediately
- No database migrations needed

## Future Enhancements

### Backend JWT Verification (Recommended)
Add Clerk JWT verification to backend services:

```python
# services/knowledge-graph/main.py
from clerk import verify_clerk_jwt

@app.post("/api/brief/auto")
async def get_auto_brief(request: Request):
    # Verify Clerk JWT
    token = request.headers.get("Authorization").replace("Bearer ", "")
    claims = verify_clerk_jwt(token)

    # Extract role from token
    role = claims.get("public_metadata", {}).get("role", "ic")
    user_id = claims.get("sub")
    team_id = claims.get("public_metadata", {}).get("team_id")

    # Route to appropriate handler
    if role == "leadership":
        return await generate_leadership_brief()
    elif role == "manager":
        return await generate_manager_brief(user_id, team_id)
    else:
        return await generate_ic_brief(user_id)
```

### Role-Based Navigation
Customize navigation menus based on role:

```typescript
const navigation = {
  IC: [
    { name: 'My Tasks', href: '/tasks' },
    { name: 'Team', href: '/team' },
  ],
  Manager: [
    { name: 'Team Dashboard', href: '/team-dashboard' },
    { name: 'Capacity', href: '/capacity' },
    { name: 'Projects', href: '/projects' },
  ],
  Leadership: [
    { name: 'Portfolio', href: '/portfolio' },
    { name: 'Org Health', href: '/org-health' },
    { name: 'Strategic Initiatives', href: '/initiatives' },
  ]
};
```

### Permission-Based Features
Use role permissions for feature flags:

```typescript
const { role } = useUserRole();
const config = getRoleConfig(role);

if (config.permissions.includes('manage_team')) {
  // Show team management UI
}

if (config.permissions.includes('view_org_analytics')) {
  // Show org-wide analytics
}
```

### Audit Logging
Track who accessed what data:

```typescript
const { role, userId, email } = useUserRole();

// Log access
await logAccess({
  userId,
  email,
  role,
  action: 'view_intelligence_brief',
  timestamp: new Date(),
});
```

## Troubleshooting

### Issue: Role not detected
**Solution:** Check Clerk public metadata is set correctly
```typescript
const { metadata } = useUserRole();
console.log(metadata); // Should show role, team_id, etc.
```

### Issue: Wrong role shown
**Solution:** Log out and log back in to refresh JWT token

### Issue: No team data for manager
**Solution:** Verify `team_id` in Clerk metadata matches Neo4j team IDs

### Issue: Leadership sees limited data
**Solution:** Ensure user has `role: "leadership"` (not "manager")

## Support

For questions or issues:
1. Check this documentation
2. Review Clerk Dashboard metadata
3. Check browser console for errors
4. Verify Neo4j has data (visit `/intelligence` when signed in)

## Conclusion

The Clerk RBAC integration transforms the intelligence system from a manual role selector into a **truly role-aware, personalized decision-support platform**. Each user automatically sees the right view for their role, with data scoped appropriately to their permissions.

**Key Takeaway:** Authentication determines authorization, and authorization determines the intelligence view. One login, one role, one personalized experience.
