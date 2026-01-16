#!/bin/bash
# Quick fix - run from ANYWHERE on server

# Go to project root
cd /home/Lenovo/IntelliBooksStudio

echo "=========================================="
echo "🚀 QUICK FIX DEPLOYMENT"
echo "=========================================="
echo ""

# Pull latest
echo "1. Pulling latest code..."
git pull origin feature/mcp-rag-infra-ui-devsecops
echo ""

# Restart backend
echo "2. Restarting backend..."
pm2 restart backend
sleep 5
echo ""

# Rebuild frontend
echo "3. Rebuilding frontend..."
cd apps/ui
pnpm run build
pm2 restart frontend
cd ../..
echo ""

echo "=========================================="
echo "✅ DONE!"
echo "=========================================="
echo ""

# Verify
echo "Verifying FORCE mode exists:"
if grep -q "FORCE MODE" services/rag/src/api/main.py; then
    echo "✅ Backend has FORCE mode"
else
    echo "❌ Backend missing FORCE mode - check git pull output above"
fi
echo ""

echo "Service status:"
pm2 list | grep -E "backend|frontend"
echo ""

echo "=========================================="
echo "Now test in browser:"
echo "1. Click 'Document History' in left panel"
echo "2. Upload a document"
echo "3. It should appear in the panel"
echo "4. Click 'Clear All Knowledge Base' button at bottom"
echo "5. All documents should disappear"
echo "=========================================="
