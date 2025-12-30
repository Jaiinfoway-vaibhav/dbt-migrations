# Intellibooks Studio Documentation

All documentation has been consolidated into the Docusaurus site.

## Accessing Documentation

### Local Development

```bash
cd docs/docusaurus
npm install
npm start
# Opens at http://localhost:3000
```

### Production

Deploy to GitHub Pages, Vercel, or as a Docker container. See [Deployment Guide](./docusaurus/docs/deployment/docusaurus.md).

## Documentation Structure

All docs are now in `docs/docusaurus/docs/`:

| Section | Location | Description |
|---------|----------|-------------|
| Getting Started | `getting-started/` | Installation, development setup |
| Architecture | `architecture/` | Agent creation, UX design |
| MCP Servers | `mcp/` | Overview and all 22 MCP servers |
| API Reference | `api/` | RAG, MCP Gateway, WebSocket APIs |
| Deployment | `deployment/` | Docker, production architecture |
| Observability | `observability/` | Logging, Sentry integration |
| Testing | `testing/` | Linting, unit tests, E2E, evaluation |
| Changelog | `changelog/` | Recent updates |

## Legacy Files

The following files in this directory are kept for reference but have been consolidated into Docusaurus:

- `DYNAMIC_AGENT_CREATION_PLAN.md` → `docusaurus/docs/architecture/agent-creation.md`
- `AGENT_CREATION_UX_PLAN.md` → `docusaurus/docs/architecture/agent-creation-ux.md`
- `DEVELOPMENT.md` → `docusaurus/docs/getting-started/development.md`
- `guides/MCP_TESTING_GUIDE.md` → `docusaurus/docs/mcp/servers.md`
- `architecture/SYSTEM_ARCHITECTURE.md` → `docusaurus/docs/deployment/production-architecture.md`
- `diagrams/DIAGRAMS.md` → Embedded in various Docusaurus pages

## API Collections

Postman collections remain in `docs/api/postman/` and are referenced from the Docusaurus API Reference section.
