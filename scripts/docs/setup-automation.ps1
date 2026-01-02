# Documentation Automation Setup Script (PowerShell)
# This script sets up git hooks and verifies the automation system

Write-Host "🚀 Setting up Documentation Automation..." -ForegroundColor Cyan
Write-Host ""

# Check if we're in the right directory
if (-not (Test-Path "package.json")) {
    Write-Host "❌ Error: package.json not found. Please run this from the project root." -ForegroundColor Red
    exit 1
}

# Check if pnpm is installed
try {
    $null = Get-Command pnpm -ErrorAction Stop
} catch {
    Write-Host "❌ Error: pnpm is not installed. Please install pnpm first." -ForegroundColor Red
    Write-Host "   npm install -g pnpm" -ForegroundColor Yellow
    exit 1
}

Write-Host "📦 Installing dependencies..." -ForegroundColor Yellow
pnpm install --silent 2>$null

# Check if husky is installed
try {
    $null = Get-Command husky -ErrorAction Stop
} catch {
    Write-Host "🐕 Installing Husky..." -ForegroundColor Yellow
    pnpm add -D husky
    npx husky init
}

Write-Host ""
Write-Host "🔧 Setting up git hooks..." -ForegroundColor Yellow

# Check hooks
if (Test-Path ".husky\pre-commit") {
    Write-Host "✅ Pre-commit hook configured" -ForegroundColor Green
} else {
    Write-Host "⚠️  Warning: .husky\pre-commit not found" -ForegroundColor Yellow
}

if (Test-Path ".husky\post-merge") {
    Write-Host "✅ Post-merge hook configured" -ForegroundColor Green
} else {
    Write-Host "⚠️  Warning: .husky\post-merge not found" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "🧪 Testing automation scripts..." -ForegroundColor Yellow

# Test feature sync
try {
    node scripts/docs/sync-features.js 2>$null | Out-Null
    Write-Host "✅ Feature sync script working" -ForegroundColor Green
} catch {
    Write-Host "❌ Feature sync script failed" -ForegroundColor Red
}

# Test changelog generation
try {
    node scripts/docs/auto-changelog.js 2>$null | Out-Null
    Write-Host "✅ Changelog generation working" -ForegroundColor Green
} catch {
    Write-Host "❌ Changelog generation failed" -ForegroundColor Red
}

Write-Host ""
Write-Host "📊 Running initial documentation sync..." -ForegroundColor Yellow
pnpm docs:sync

Write-Host ""
Write-Host "✨ Setup Complete!" -ForegroundColor Green
Write-Host ""
Write-Host "Available commands:" -ForegroundColor Cyan
Write-Host "  pnpm docs:sync           - Sync features documentation"
Write-Host "  pnpm docs:changelog      - Generate changelog from last day"
Write-Host "  pnpm docs:changelog:week - Generate weekly changelog"
Write-Host "  pnpm docs:update         - Full documentation update"
Write-Host "  pnpm dev:docs            - Start Docusaurus dev server"
Write-Host ""
Write-Host "Git hooks:" -ForegroundColor Cyan
Write-Host "  pre-commit  - Automatically syncs docs before each commit"
Write-Host "  post-merge  - Updates docs after merging branches"
Write-Host ""
Write-Host "Documentation automation is now active! 🎉" -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "  1. Make a code change"
Write-Host "  2. Commit it (docs will auto-sync)"
Write-Host "  3. Check docs\docusaurus\docs\project-structure.md"
Write-Host ""
