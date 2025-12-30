---
sidebar_position: 1
---

# Observability

Intellibooks Studio includes comprehensive observability features for monitoring, logging, and error tracking.

## Components

### 1. Sentry Integration

Error tracking and performance monitoring across all services.

#### Backend (Python)

```python
from packages.shared.sentry_config import init_sentry, capture_exception

# Initialize in your service
init_sentry(
    service_name="rag-service",
    enable_fastapi=True,
    traces_sample_rate=0.2,
)
```

#### Frontend (Next.js)

Automatically configured via:
- `apps/ui/sentry.client.config.ts` - Client-side errors
- `apps/ui/sentry.server.config.ts` - Server-side errors
- `apps/ui/sentry.edge.config.ts` - Edge middleware errors

#### Features
- Automatic error capture
- Performance tracing
- Session replay (frontend)
- Release tracking
- Source map uploads in CI

### 2. Structured Logging

Located in `packages/observability/src/logger.ts`:

```typescript
import { Logger } from '@intellibooks/observability';

const logger = new Logger('my-service');
logger.info('Processing document', { docId: '123' });
logger.error('Failed to process', { error, docId: '123' });
```

Features:
- JSON structured output
- Correlation IDs
- Request context
- Log levels (debug, info, warn, error)

### 3. Metrics Collection

Located in `packages/observability/src/metrics.ts`:

```typescript
import { Metrics } from '@intellibooks/observability';

// Counter
Metrics.increment('documents.processed');

// Gauge
Metrics.gauge('queue.size', queueLength);

// Histogram
Metrics.histogram('response.time', responseMs);
```

### 4. Express Middleware

For HTTP services:

```typescript
import { observabilityMiddleware } from '@intellibooks/observability';

app.use(observabilityMiddleware({
  serviceName: 'my-service',
  enableTracing: true,
}));
```

## Configuration

### Environment Variables

```bash
# Sentry
SENTRY_DSN=https://xxx@sentry.io/xxx
SENTRY_ENVIRONMENT=production
SENTRY_RELEASE=1.0.0

# Logging
LOG_LEVEL=info
LOG_FORMAT=json

# Metrics
METRICS_ENABLED=true
```

### CI/CD Integration

Add to GitHub repository secrets:
```
SENTRY_AUTH_TOKEN=sntrys_xxx
```

Source maps are automatically uploaded on main branch pushes.

## Dashboards

### Sentry Dashboard

- Error trends
- Performance insights
- Session replays
- Release health

### Custom Dashboards

Consider setting up:
- Grafana for metrics visualization
- ELK stack for log aggregation
- Jaeger for distributed tracing

## Best Practices

1. **Always capture context** - Include relevant data with errors
2. **Use structured logging** - Avoid string concatenation
3. **Set appropriate sample rates** - Balance visibility vs cost
4. **Create alerts** - Set up Sentry alerts for critical errors
5. **Monitor releases** - Track error rates per release
