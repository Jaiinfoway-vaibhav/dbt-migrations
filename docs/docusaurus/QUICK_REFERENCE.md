# Documentation Quick Reference

## 🚀 Setup (One-time)

```bash
# Run setup script
bash scripts/docs/setup-automation.sh
# or on Windows:
powershell scripts/docs/setup-automation.ps1
```

## 📝 Daily Commands

```bash
# Sync all features (when you add services/MCP servers)
pnpm docs:sync

# Generate changelog (before releases)
pnpm docs:changelog:week

# Full update (recommended weekly)
pnpm docs:update

# Start dev server
pnpm dev:docs
```

## 🎯 Common Tasks

### Adding a New Feature to Homepage

1. Open `docs/docusaurus/src/pages/index.tsx`
2. Add to one of the feature arrays:
   - `CoreFeatures` - RAG, MCP, Knowledge Graphs
   - `AgentFeatures` - Agent Builder, Real-time, Batch
   - `PlatformFeatures` - A/B Testing, Monitoring, Infrastructure
3. Create SVG icon in `docs/docusaurus/static/img/`
4. Add link to documentation

### Adding a New MCP Server

1. Create folder in `mcp-servers/your-server/`
2. Add `package.json` with description
3. Run `pnpm docs:sync`
4. Check output for MCP count
5. Update homepage if count changed

### Creating a Changelog

```bash
# Last day
pnpm docs:changelog

# Last week
pnpm docs:changelog:week

# Last month
pnpm docs:changelog:month

# Custom period
node scripts/docs/auto-changelog.js "14 days ago"

# With custom title
node scripts/docs/auto-changelog.js "7 days ago" "Release 2.0"
```

## 📊 Commit Prefixes

Use these for automatic categorization:

| Prefix | Category | Example |
|--------|----------|---------|
| `feat:` | ✨ New Features | `feat: add agent builder` |
| `fix:` | 🐛 Bug Fixes | `fix: resolve login issue` |
| `perf:` | ⚡ Performance | `perf: optimize queries` |
| `refactor:` | ♻️ Refactoring | `refactor: clean up code` |
| `docker:` | 🏗️ Infrastructure | `docker: add Airflow` |
| `test:` | 🧪 Tests | `test: add unit tests` |
| `docs:` | 📚 Documentation | `docs: update README` |
| `chore:` | 🔧 Maintenance | `chore: update deps` |

## 🔍 Verification

```bash
# Check feature count
pnpm docs:sync

# View recent commits
git log --oneline --since="7 days ago"

# Preview docs locally
pnpm dev:docs
```

## 🤖 Automation Status

- ✅ **Pre-commit hook** - Syncs docs before commit
- ✅ **Post-merge hook** - Updates after merge
- ✅ **GitHub Actions** - Daily at 2 AM UTC
- ✅ **Auto-deployment** - Deploys to GitHub Pages

## 📁 Key Files

| File | Purpose |
|------|---------|
| `docs/docusaurus/src/pages/index.tsx` | Homepage |
| `docs/docusaurus/docs/changelog/` | Changelogs |
| `scripts/docs/sync-features.js` | Feature sync |
| `scripts/docs/auto-changelog.js` | Changelog gen |
| `.github/workflows/docs-sync.yml` | CI/CD |

## 🆘 Troubleshooting

**Hooks not running?**
```bash
chmod +x .husky/pre-commit .husky/post-merge
```

**MCP count wrong?**
```bash
pnpm docs:sync  # Check actual count
# Then update homepage manually
```

**Need to skip hooks?**
```bash
git commit --no-verify -m "message"
```

## 🔗 Full Guides

- [AUTO_DOCUMENTATION.md](AUTO_DOCUMENTATION.md) - Complete guide
- [DOCUMENTATION_AUTOMATION.md](../DOCUMENTATION_AUTOMATION.md) - Overview & setup

---

**Pro Tip:** Run `pnpm docs:update` before every release to ensure docs are current!
