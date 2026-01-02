# Auto-Documentation System

This document explains how the automated documentation system works in Intellibooks Studio.

## Overview

The documentation system automatically detects and updates documentation when you make changes to the project. It includes:

1. **Feature Detection** - Automatically scans for new services and MCP servers
2. **Changelog Generation** - Creates changelog entries from git commits
3. **Git Hooks** - Updates docs on commit and merge
4. **GitHub Actions** - Scheduled documentation updates and deployment

## How It Works

### 1. Feature Detection (`sync-features.js`)

Automatically scans your project to detect:
- JavaScript/TypeScript services (from `apps/`, `services/`, `packages/`)
- Python services (identified by `requirements.txt` or `pyproject.toml`)
- MCP servers (from `mcp-servers/` directory)
- Docker services (from `docker-compose.yml`)

**What it does:**
- Counts all services and MCP servers
- Checks if the homepage MCP count is accurate
- Generates a `project-structure.md` document

**Run manually:**
```bash
pnpm docs:sync
```

### 2. Changelog Generation (`auto-changelog.js`)

Generates changelog entries from git commits with automatic categorization:

**Categories:**
- ✨ New Features (`feat`, `feature`, `add`)
- 🐛 Bug Fixes (`fix`, `bugfix`, `patch`)
- ⚡ Performance Improvements (`perf`, `performance`, `optimize`)
- ♻️ Refactoring (`refactor`, `clean`, `improve`)
- 🏗️ Infrastructure (`docker`, `infra`, `deploy`, `k8s`)
- 🧪 Tests (`test`, `tests`)
- 📚 Documentation (`docs`, `documentation`)
- 🔧 Maintenance & Other (`chore`, `build`, `ci`)

**Run manually:**
```bash
# Generate changelog from commits in last day
pnpm docs:changelog

# Generate changelog from last week
pnpm docs:changelog:week

# Generate changelog from last month
pnpm docs:changelog:month

# Custom time range
node scripts/docs/auto-changelog.js "14 days ago"
```

### 3. Git Hooks

#### Pre-commit Hook
Runs before each commit:
- Syncs feature documentation
- Adds auto-generated docs to the commit

#### Post-merge Hook
Runs after merging branches:
- Checks for documentation updates
- Generates changelog for recent changes

**Setup Husky (if not already done):**
```bash
pnpm add -D husky
npx husky init
```

### 4. GitHub Actions Workflow

**Triggers:**
- Push to `main` or `development` branches
- Pull requests to `main` or `development`
- Daily at 2 AM UTC (scheduled)
- Manual trigger via GitHub UI

**What it does:**
1. Syncs feature documentation
2. Generates changelog
3. Creates a PR if changes detected
4. Builds Docusaurus
5. Deploys to GitHub Pages (main branch only)

**Manual trigger:**
1. Go to GitHub Actions tab
2. Select "Documentation Sync" workflow
3. Click "Run workflow"
4. Optionally specify changelog time range

## Usage Guide

### Daily Workflow

1. **Make code changes** - Add services, features, or fixes
2. **Commit your changes** - Pre-commit hook auto-syncs docs
3. **Merge to development** - Post-merge hook generates changelog
4. **CI runs automatically** - Docs are updated and deployed

### Manual Updates

Update all documentation:
```bash
pnpm docs:update
```

This runs:
- `docs:sync` - Sync features
- `docs:changelog:week` - Generate weekly changelog

### Build and Preview

Build documentation locally:
```bash
pnpm docs:build
```

Serve built documentation:
```bash
pnpm docs:serve
```

Start dev server:
```bash
pnpm dev:docs
```

## Customization

### Modify Feature Detection

Edit `scripts/docs/sync-features.js` to:
- Add new service directories
- Change service categorization
- Customize report format

### Customize Changelog Format

Edit `scripts/docs/auto-changelog.js` to:
- Add/remove categories
- Change commit categorization rules
- Modify markdown output

### Update Git Hooks

Modify hooks in `.husky/`:
- `.husky/pre-commit` - Before commits
- `.husky/post-merge` - After merges

### Configure GitHub Actions

Edit `.github/workflows/docs-sync.yml` to:
- Change schedule (cron expression)
- Modify trigger conditions
- Customize deployment settings

## Best Practices

### Commit Message Format

Use conventional commit format for better changelog generation:

```
feat: add new authentication feature
fix: resolve login redirect issue
perf: optimize database queries
docs: update API documentation
chore: update dependencies
```

### Adding New Services

When adding a new service:
1. Add a `package.json` with `name` and `description`
2. Run `pnpm docs:sync` to update documentation
3. The homepage will show a warning if MCP count needs updating

### Adding MCP Servers

When adding a new MCP server:
1. Create folder in `mcp-servers/`
2. Add `package.json` with description
3. Run `pnpm docs:sync`
4. Manually update homepage count if needed

### Keeping Docs Fresh

**Recommended schedule:**
- Run `pnpm docs:sync` when adding services
- Run `pnpm docs:changelog:week` before releases
- Let CI handle daily updates automatically

## Troubleshooting

### Docs not updating?

Check:
1. Are git hooks executable? `chmod +x .husky/*`
2. Is Husky installed? `npx husky init`
3. Run manually: `pnpm docs:update`

### MCP count mismatch?

Run sync to see the actual count:
```bash
pnpm docs:sync
```

Update homepage manually in:
`docs/docusaurus/src/pages/index.tsx`

### Changelog not generating?

Ensure git history is available:
```bash
git log --since="7 days ago"
```

If no commits, the changelog will be empty.

### GitHub Actions failing?

Check:
1. Repository secrets are configured
2. GitHub Pages is enabled
3. Workflow has required permissions

## Advanced Features

### Custom Changelog Titles

Generate changelog with custom title:
```bash
node scripts/docs/auto-changelog.js "7 days ago" "Release 2.0 Changes"
```

### Integration with Release Process

Add to release script:
```json
"release": "pnpm docs:update && pnpm build && pnpm deploy"
```

### Monitoring Documentation Health

The sync script will warn you about:
- MCP count mismatches
- Missing service descriptions
- Outdated project structure

## Files Reference

| File | Purpose |
|------|---------|
| `scripts/docs/auto-changelog.js` | Changelog generation |
| `scripts/docs/sync-features.js` | Feature detection and sync |
| `.husky/pre-commit` | Pre-commit git hook |
| `.husky/post-merge` | Post-merge git hook |
| `.github/workflows/docs-sync.yml` | CI/CD workflow |
| `docs/docusaurus/docs/changelog/` | Generated changelogs |
| `docs/docusaurus/docs/project-structure.md` | Auto-generated structure |

## Support

For issues or questions about the auto-documentation system:
1. Check this guide
2. Review script output for warnings
3. Check GitHub Actions logs
4. Open an issue in the repository

---

**Last Updated:** January 2, 2026
