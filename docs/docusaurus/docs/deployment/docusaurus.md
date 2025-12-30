---
sidebar_position: 3
---

# Docusaurus Deployment

Guide to deploying the Intellibooks Studio documentation site.

## Overview

The documentation site is built with Docusaurus 3.x and can be deployed in several ways:

1. **Static hosting** (recommended) - GitHub Pages, Netlify, Vercel
2. **Docker container** - Serve from nginx
3. **Integrated** - Serve from Next.js UI

## Local Development

```bash
cd docs/docusaurus

# Install dependencies
npm install

# Start dev server
npm start
# Opens at http://localhost:3000
```

## Building for Production

```bash
cd docs/docusaurus

# Build static files
npm run build

# Preview build locally
npm run serve
```

Output: `docs/docusaurus/build/` (static HTML/CSS/JS)

## Deployment Options

### Option 1: GitHub Pages (Recommended)

Free hosting directly from your repository.

**Setup:**

1. Update `docusaurus.config.ts`:

```typescript
const config: Config = {
  url: 'https://intellibooks.github.io',
  baseUrl: '/intellibooks-studio/',
  organizationName: 'intellibooks',
  projectName: 'intellibooks-studio',
  deploymentBranch: 'gh-pages',
};
```

2. Add GitHub Action:

```yaml
# .github/workflows/docs.yml
name: Deploy Docs

on:
  push:
    branches: [main]
    paths:
      - 'docs/docusaurus/**'

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Setup Node.js
        uses: actions/setup-node@v4
        with:
          node-version: '20'

      - name: Install dependencies
        working-directory: docs/docusaurus
        run: npm ci

      - name: Build
        working-directory: docs/docusaurus
        run: npm run build

      - name: Deploy to GitHub Pages
        uses: peaceiris/actions-gh-pages@v3
        with:
          github_token: ${{ secrets.GITHUB_TOKEN }}
          publish_dir: docs/docusaurus/build
```

**Access:** `https://intellibooks.github.io/intellibooks-studio/`

### Option 2: Docker Container

For self-hosted deployments or integration with other services.

**Dockerfile:**

```dockerfile
# docs/docusaurus/Dockerfile
FROM node:20-alpine AS builder

WORKDIR /app
COPY package*.json ./
RUN npm ci

COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=builder /app/build /usr/share/nginx/html
COPY nginx.conf /etc/nginx/nginx.conf

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
```

**nginx.conf:**

```nginx
# docs/docusaurus/nginx.conf
events {
    worker_connections 1024;
}

http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    server {
        listen 80;
        server_name localhost;
        root /usr/share/nginx/html;
        index index.html;

        location / {
            try_files $uri $uri/ /index.html;
        }

        # Cache static assets
        location ~* \.(js|css|png|jpg|jpeg|gif|ico|svg|woff|woff2)$ {
            expires 1y;
            add_header Cache-Control "public, immutable";
        }
    }
}
```

**Build and run:**

```bash
cd docs/docusaurus

# Build image
docker build -t intellibooks-docs .

# Run container
docker run -p 8090:80 intellibooks-docs

# Access at http://localhost:8090
```

**Add to docker-compose.yml:**

```yaml
# infrastructure/docker/docker-compose.yml
services:
  docs:
    build:
      context: ../../docs/docusaurus
      dockerfile: Dockerfile
    container_name: intellibooks-docs
    ports:
      - "8090:80"
    profiles:
      - tools
    networks:
      - intellibooks-network
```

### Option 3: Vercel/Netlify

**Vercel:**

1. Connect repository
2. Set root directory: `docs/docusaurus`
3. Build command: `npm run build`
4. Output directory: `build`

**Netlify:**

```toml
# docs/docusaurus/netlify.toml
[build]
  base = "docs/docusaurus"
  command = "npm run build"
  publish = "build"

[[redirects]]
  from = "/*"
  to = "/index.html"
  status = 200
```

### Option 4: Serve from Next.js UI

Integrate docs into the main UI application.

**Add to Next.js:**

```typescript
// apps/ui/next.config.ts
const nextConfig = {
  async rewrites() {
    return [
      {
        source: '/docs/:path*',
        destination: 'http://localhost:8090/:path*', // Docusaurus container
      },
    ];
  },
};
```

Or embed the built docs:

```bash
# Build docs
cd docs/docusaurus && npm run build

# Copy to Next.js public folder
cp -r build ../apps/ui/public/docs
```

## Environment Variables

```bash
# docs/docusaurus/.env
# Optional: Analytics
DOCUSAURUS_TRACKING_ID=G-XXXXXXXXXX

# Optional: Algolia search
ALGOLIA_APP_ID=xxx
ALGOLIA_API_KEY=xxx
ALGOLIA_INDEX_NAME=intellibooks
```

## Search Integration

### Algolia DocSearch

```typescript
// docusaurus.config.ts
themeConfig: {
  algolia: {
    appId: 'YOUR_APP_ID',
    apiKey: 'YOUR_SEARCH_API_KEY',
    indexName: 'intellibooks',
  },
},
```

### Local Search (offline)

```bash
npm install @easyops-cn/docusaurus-search-local
```

```typescript
// docusaurus.config.ts
themes: [
  [
    '@easyops-cn/docusaurus-search-local',
    {
      hashed: true,
      language: ['en'],
    },
  ],
],
```

## Recommended Setup

For most cases, we recommend:

1. **Development**: Local `npm start`
2. **Staging**: Docker container in dev environment
3. **Production**: GitHub Pages (free, automatic deploys)

The documentation doesn't need its own always-running container in production - static hosting is simpler and faster.
