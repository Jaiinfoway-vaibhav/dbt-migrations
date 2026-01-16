#!/bin/bash
# Complete deployment and testing script
# Run this on the SERVER

set -e

echo "=========================================="
echo "🚀 DEPLOYING BACKEND + FRONTEND"
echo "=========================================="
echo ""

cd /home/Lenovo/IntelliBooksStudio

# 1. Pull latest code
echo "📥 Pulling latest code..."
git fetch origin
git pull origin feature/mcp-rag-infra-ui-devsecops
echo ""

# 2. Check what we pulled
echo "📋 Latest commits:"
git log -3 --oneline
echo ""

# 3. Verify backend has FORCE mode
echo "🔍 Verifying FORCE mode in backend..."
if grep -q "FORCE MODE" services/rag/src/api/main.py; then
    echo "✅ FORCE MODE found"
else
    echo "❌ FORCE MODE NOT found - deployment needed!"
    exit 1
fi
echo ""

# 4. Restart backend
echo "🔄 Restarting backend..."
pm2 restart backend
sleep 10
echo ""

# 5. Check backend health
echo "🏥 Checking backend health..."
curl -s http://localhost:8002/health | python3 -m json.tool
echo ""

# 6. Build and restart frontend
echo "🎨 Building frontend..."
cd apps/ui
pnpm run build
echo ""

echo "🔄 Restarting frontend..."
pm2 restart frontend
cd ../..
echo ""

# 7. Verify services
echo "=========================================="
echo "✅ DEPLOYMENT COMPLETE"
echo "=========================================="
echo ""
echo "Services status:"
pm2 list
echo ""

# 8. Test upload and clear
echo "=========================================="
echo "📋 MANUAL TESTING STEPS:"
echo "=========================================="
echo ""
echo "1. Upload a document:"
echo "   - Open: http://$(hostname -I | awk '{print $1}'):3000"
echo "   - Click 'Document History' in left sidebar"
echo "   - Click 'Upload New Document'"
echo "   - Upload a small file"
echo "   - Document should appear in the panel"
echo ""
echo "2. Verify document saved:"
echo "   docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c \"SELECT document_id, filename, chunks_count FROM documents ORDER BY created_at DESC LIMIT 3;\""
echo ""
echo "3. Verify chunks have user_id:"
echo "   docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c \"SELECT metadata->>'filename', metadata->>'user_id', metadata->>'document_id' FROM document_embeddings LIMIT 3;\""
echo ""
echo "4. Test Clear Knowledge Base:"
echo "   - In Document History panel, click 'Clear All Knowledge Base' at bottom"
echo "   - Confirm the warning"
echo "   - All documents should disappear"
echo ""
echo "5. Verify clear worked:"
echo "   docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c \"SELECT COUNT(*) FROM document_embeddings;\""
echo "   # Should show 0"
echo ""
echo "6. Check backend logs for FORCE MODE:"
echo "   pm2 logs backend --lines 50 | grep 'FORCE MODE'"
echo ""
echo "=========================================="
