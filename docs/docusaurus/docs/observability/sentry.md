---
sidebar_position: 2
---

# Sentry Error Tracking

Complete guide to using Sentry for error tracking and performance monitoring in Intellibooks Studio.

## Overview

Sentry is integrated across:
- **Backend** (Python FastAPI services)
- **Frontend** (Next.js UI)
- **CI/CD** (Source map uploads)

## Setup

### 1. Create Sentry Account

1. Go to [sentry.io](https://sentry.io)
2. Create a new project for each:
   - `intellibooks-ui` (Next.js)
   - `intellibooks-rag` (Python)
   - `intellibooks-websocket` (Python)

### 2. Get DSN

From Sentry dashboard: **Settings > Projects > [Project] > Client Keys (DSN)**

Format: `https://xxx@sentry.io/xxx`

### 3. Configure Environment Variables

```bash
# .env
# Backend (Python services)
SENTRY_DSN=https://xxx@sentry.io/123

# Frontend (Next.js)
NEXT_PUBLIC_SENTRY_DSN=https://xxx@sentry.io/456

# CI/CD (for source maps)
SENTRY_AUTH_TOKEN=sntrys_xxx
SENTRY_ORG=your-org
SENTRY_PROJECT=intellibooks-ui
```

## Backend Integration (Python)

### Configuration

**Location:** `packages/shared/sentry_config.py`

```python
from shared.sentry_config import init_sentry, capture_exception, capture_message

# Initialize in main.py
init_sentry(
    service_name="rag-service",
    enable_fastapi=True,
    traces_sample_rate=0.2,  # 20% of requests traced
    profiles_sample_rate=0.1,  # 10% profiled
)
```

### Manual Error Capture

```python
from shared.sentry_config import capture_exception, capture_message

try:
    process_document(doc)
except Exception as e:
    # Capture exception with extra context
    capture_exception(e, extra={
        "document_id": doc.id,
        "user_id": user_id,
    })
    raise

# Capture informational message
capture_message(
    "Document processed successfully",
    level="info",
    extra={"document_id": doc.id}
)
```

### Adding Context

```python
import sentry_sdk

# Set user context
sentry_sdk.set_user({
    "id": user_id,
    "email": user_email,
})

# Set tags (searchable)
sentry_sdk.set_tag("service", "rag")
sentry_sdk.set_tag("environment", "production")

# Set extra data
sentry_sdk.set_extra("document_count", 150)
```

### Custom Spans

```python
import sentry_sdk

with sentry_sdk.start_span(op="db.query", description="Fetch documents") as span:
    span.set_tag("query_type", "vector_search")
    results = db.search(query)
    span.set_data("result_count", len(results))
```

## Frontend Integration (Next.js)

### Configuration Files

**Client-side:** `apps/ui/sentry.client.config.ts`

```typescript
import * as Sentry from "@sentry/nextjs";

Sentry.init({
  dsn: process.env.NEXT_PUBLIC_SENTRY_DSN,
  enabled: process.env.NODE_ENV === "production",
  tracesSampleRate: 0.1,
  replaysOnErrorSampleRate: 1.0,  // 100% replay on error
  replaysSessionSampleRate: 0.01, // 1% normal sessions
});
```

**Server-side:** `apps/ui/sentry.server.config.ts`

```typescript
import * as Sentry from "@sentry/nextjs";

Sentry.init({
  dsn: process.env.NEXT_PUBLIC_SENTRY_DSN,
  enabled: process.env.NODE_ENV === "production",
  tracesSampleRate: 0.1,
});
```

**Edge:** `apps/ui/sentry.edge.config.ts`

```typescript
import * as Sentry from "@sentry/nextjs";

Sentry.init({
  dsn: process.env.NEXT_PUBLIC_SENTRY_DSN,
  enabled: process.env.NODE_ENV === "production",
  tracesSampleRate: 0.1,
});
```

### Manual Error Capture

```typescript
import * as Sentry from "@sentry/nextjs";

try {
  await uploadDocument(file);
} catch (error) {
  Sentry.captureException(error, {
    extra: {
      fileName: file.name,
      fileSize: file.size,
    },
  });
  throw error;
}
```

### Error Boundary

```tsx
// components/ErrorBoundary.tsx
import * as Sentry from "@sentry/nextjs";

export function ErrorBoundary({ children }: { children: React.ReactNode }) {
  return (
    <Sentry.ErrorBoundary
      fallback={<ErrorFallback />}
      onError={(error, componentStack) => {
        console.error("Error caught by boundary:", error);
      }}
    >
      {children}
    </Sentry.ErrorBoundary>
  );
}
```

### User Feedback

```typescript
import * as Sentry from "@sentry/nextjs";

// Show feedback dialog after error
Sentry.showReportDialog({
  eventId: Sentry.lastEventId(),
  user: {
    email: user.email,
    name: user.name,
  },
});
```

## Session Replay

Capture user sessions for debugging:

```typescript
// sentry.client.config.ts
import * as Sentry from "@sentry/nextjs";

Sentry.init({
  dsn: process.env.NEXT_PUBLIC_SENTRY_DSN,
  integrations: [
    Sentry.replayIntegration({
      maskAllText: false,  // Show text (careful with PII)
      blockAllMedia: true, // Block media for privacy
    }),
  ],
  replaysSessionSampleRate: 0.1,  // 10% of sessions
  replaysOnErrorSampleRate: 1.0,  // 100% when error occurs
});
```

## Performance Monitoring

### Backend

```python
# Automatic tracing with FastAPI
init_sentry(
    service_name="rag-service",
    enable_fastapi=True,
    traces_sample_rate=0.2,
)

# Custom performance tracking
import sentry_sdk

@sentry_sdk.trace
def expensive_operation():
    # Automatically traced
    pass
```

### Frontend

```typescript
// Automatic page load tracing
Sentry.init({
  integrations: [
    Sentry.browserTracingIntegration(),
  ],
  tracesSampleRate: 0.1,
});

// Manual transaction
const transaction = Sentry.startTransaction({
  name: "Document Upload",
  op: "upload",
});

try {
  await uploadDocument(file);
  transaction.setStatus("ok");
} catch (error) {
  transaction.setStatus("error");
  throw error;
} finally {
  transaction.finish();
}
```

## CI/CD Integration

### Source Map Upload

```yaml
# .github/workflows/ci.yml
- name: Build with source maps
  run: pnpm build
  env:
    SENTRY_AUTH_TOKEN: ${{ secrets.SENTRY_AUTH_TOKEN }}

- name: Upload source maps
  run: npx @sentry/cli sourcemaps upload ./apps/ui/.next
  env:
    SENTRY_AUTH_TOKEN: ${{ secrets.SENTRY_AUTH_TOKEN }}
    SENTRY_ORG: ${{ secrets.SENTRY_ORG }}
    SENTRY_PROJECT: intellibooks-ui
```

### Release Tracking

```yaml
- name: Create Sentry release
  run: |
    npx @sentry/cli releases new ${{ github.sha }}
    npx @sentry/cli releases set-commits ${{ github.sha }} --auto
    npx @sentry/cli releases finalize ${{ github.sha }}
  env:
    SENTRY_AUTH_TOKEN: ${{ secrets.SENTRY_AUTH_TOKEN }}
```

## Viewing Errors

### Dashboard

1. Go to [sentry.io](https://sentry.io)
2. Select your project
3. View **Issues** tab for errors

### Key Views

- **Issues**: All errors grouped by type
- **Performance**: Transaction traces and latency
- **Releases**: Errors by deployment
- **Replays**: Session recordings

### Filtering

```
# Search by tag
service:rag-service

# Search by user
user.email:user@example.com

# Search by environment
environment:production
```

## Alerts

### Setup Alerts

1. Go to **Alerts > Create Alert Rule**
2. Configure conditions:
   - When: An issue is first seen
   - If: Event frequency > 10 per hour
   - Then: Send email/Slack notification

### Slack Integration

1. Go to **Settings > Integrations > Slack**
2. Connect workspace
3. Configure alert channel

## Best Practices

1. **Sample rates**: Start low (10-20%), increase as needed
2. **Sensitive data**: Use `beforeSend` to filter PII
3. **Environment tags**: Always set `environment`
4. **Release tracking**: Associate errors with deployments
5. **User context**: Set user ID for correlation
6. **Custom tags**: Add searchable metadata
7. **Performance budget**: Monitor Web Vitals
8. **Alert fatigue**: Configure meaningful alert thresholds

## Filtering Sensitive Data

```python
# Backend
def before_send(event, hint):
    # Remove sensitive headers
    if "request" in event and "headers" in event["request"]:
        event["request"]["headers"] = {
            k: v for k, v in event["request"]["headers"].items()
            if k.lower() not in ["authorization", "cookie"]
        }
    return event

sentry_sdk.init(
    dsn=dsn,
    before_send=before_send,
)
```

```typescript
// Frontend
Sentry.init({
  beforeSend(event) {
    // Scrub sensitive data
    if (event.request?.cookies) {
      event.request.cookies = {};
    }
    return event;
  },
});
```

## Troubleshooting

### Events not appearing

1. Check DSN is correct
2. Verify `enabled: true` in production
3. Check sample rate > 0
4. Look at browser console for Sentry errors

### Source maps not working

1. Verify `SENTRY_AUTH_TOKEN` is set
2. Check release version matches
3. Ensure source maps are uploaded before deploy

### Too many events

1. Lower `tracesSampleRate`
2. Add filtering in `beforeSend`
3. Ignore known/expected errors
