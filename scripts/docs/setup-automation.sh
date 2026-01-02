#!/bin/bash
# Documentation Automation Setup Script
# This script sets up git hooks and verifies the automation system

set -e

echo "🚀 Setting up Documentation Automation..."
echo ""

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Check if we're in the right directory
if [ ! -f "package.json" ]; then
    echo -e "${RED}❌ Error: package.json not found. Please run this from the project root.${NC}"
    exit 1
fi

# Check if pnpm is installed
if ! command -v pnpm &> /dev/null; then
    echo -e "${RED}❌ Error: pnpm is not installed. Please install pnpm first.${NC}"
    echo "   npm install -g pnpm"
    exit 1
fi

echo -e "${YELLOW}📦 Installing dependencies...${NC}"
pnpm install --silent 2>/dev/null || true

# Check if husky is installed
if ! command -v husky &> /dev/null; then
    echo -e "${YELLOW}🐕 Installing Husky...${NC}"
    pnpm add -D husky
    npx husky init
fi

echo ""
echo -e "${YELLOW}🔧 Setting up git hooks...${NC}"

# Make hooks executable
if [ -f ".husky/pre-commit" ]; then
    chmod +x .husky/pre-commit
    echo -e "${GREEN}✅ Pre-commit hook configured${NC}"
else
    echo -e "${RED}⚠️  Warning: .husky/pre-commit not found${NC}"
fi

if [ -f ".husky/post-merge" ]; then
    chmod +x .husky/post-merge
    echo -e "${GREEN}✅ Post-merge hook configured${NC}"
else
    echo -e "${RED}⚠️  Warning: .husky/post-merge not found${NC}"
fi

echo ""
echo -e "${YELLOW}🧪 Testing automation scripts...${NC}"

# Test feature sync
if node scripts/docs/sync-features.js &>/dev/null; then
    echo -e "${GREEN}✅ Feature sync script working${NC}"
else
    echo -e "${RED}❌ Feature sync script failed${NC}"
fi

# Test changelog generation
if node scripts/docs/auto-changelog.js &>/dev/null; then
    echo -e "${GREEN}✅ Changelog generation working${NC}"
else
    echo -e "${RED}❌ Changelog generation failed${NC}"
fi

echo ""
echo -e "${YELLOW}📊 Running initial documentation sync...${NC}"
pnpm docs:sync

echo ""
echo -e "${GREEN}✨ Setup Complete!${NC}"
echo ""
echo "Available commands:"
echo "  pnpm docs:sync           - Sync features documentation"
echo "  pnpm docs:changelog      - Generate changelog from last day"
echo "  pnpm docs:changelog:week - Generate weekly changelog"
echo "  pnpm docs:update         - Full documentation update"
echo "  pnpm dev:docs            - Start Docusaurus dev server"
echo ""
echo "Git hooks:"
echo "  pre-commit  - Automatically syncs docs before each commit"
echo "  post-merge  - Updates docs after merging branches"
echo ""
echo -e "${GREEN}Documentation automation is now active! 🎉${NC}"
echo ""
echo "Next steps:"
echo "  1. Make a code change"
echo "  2. Commit it (docs will auto-sync)"
echo "  3. Check docs/docusaurus/docs/project-structure.md"
echo ""
