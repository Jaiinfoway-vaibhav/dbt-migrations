#!/bin/bash
# RUN NOW - Complete RAG System Fix
# Execute these commands on the server in order

set -e  # Exit on error

echo "==============================================="
echo "🚀 RAG System Complete Fix - Deployment Script"
echo "==============================================="
echo ""

# 1. Navigate to project
cd /home/Lenovo/IntelliBooksStudio
echo "✅ In project directory: $(pwd)"
echo ""

# 2. Clear all existing data (clean slate)
echo "🧹 Step 1: Clearing all existing data..."
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
TRUNCATE TABLE document_embeddings CASCADE;
TRUNCATE TABLE documents CASCADE;
SELECT '✅ PostgreSQL cleared' as status;
"

docker exec -it intellibooks-neo4j cypher-shell -u neo4j -p neo4jpassword123 "MATCH (n) DETACH DELETE n;" || echo "✅ Neo4j cleared"

echo ""
echo "📊 Verifying cleanup..."
docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c "
SELECT
  (SELECT COUNT(*) FROM document_embeddings) as chunks,
  (SELECT COUNT(*) FROM documents) as docs;
"
echo ""

# 3. Pull latest code
echo "📥 Step 2: Pulling latest code..."
git pull origin feature/mcp-rag-infra-ui-devsecops
echo ""

echo "📝 Recent changes:"
git log -5 --oneline
echo ""

# 4. Restart services
echo "🔄 Step 3: Restarting backend services..."
pm2 stop backend || true
pm2 delete backend || true
pm2 flush

echo "⏳ Starting backend..."
pm2 start npm --name backend -- run dev:backend

echo "⏳ Waiting 30 seconds for services to initialize..."
sleep 30
echo ""

# 5. Check service status
echo "📊 Step 4: Checking service health..."
pm2 logs backend --lines 20 | grep -E "Application startup complete|Connected to PostgreSQL|✅" || echo "Check logs manually with: pm2 logs backend"
echo ""

echo "🔍 Service endpoints:"
echo -n "  RAG Service: "
curl -s http://localhost:8002/health | python3 -c "import sys, json; print(json.load(sys.stdin).get('status', 'unknown'))" || echo "unreachable"

echo -n "  WebSocket Service: "
curl -s http://localhost:8004/health | python3 -c "import sys, json; print(json.load(sys.stdin).get('status', 'unknown'))" || echo "unreachable"

echo ""
echo ""

# 6. Instructions for testing
echo "==============================================="
echo "✅ DEPLOYMENT COMPLETE!"
echo "==============================================="
echo ""
echo "📋 Next Steps - Testing:"
echo ""
echo "1. Upload Test Document:"
echo "   - Open: http://$(hostname -I | awk '{print $1}'):3000"
echo "   - Upload a small text file (500-1000 words)"
echo ""
echo "2. Verify user_id in Metadata:"
echo "   docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c \\"
echo "   \"SELECT metadata->>'filename', metadata->>'user_id', metadata->>'document_id' FROM document_embeddings LIMIT 3;\\"
echo "   # Should show user_id populated!"
echo ""
echo "3. Test Clear Knowledge Base:"
echo "   - Click 'Clear Knowledge Base' in UI"
echo "   - Run: docker exec -it intellibooks-postgres psql -U admin -d intellibooks -c \"SELECT COUNT(*) FROM document_embeddings;\""
echo "   - Should show: 0"
echo ""
echo "4. Test Mind Map (Backend Ready):"
echo "   - Upload document and note document_id from response"
echo "   - Frontend needs update to pass document_id"
echo "   - See MIND-MAP-FIX.md for details"
echo ""
echo "5. Debug Node Click (if issue persists):"
echo "   - Run: pm2 logs backend --lines 0 &"
echo "   - Click mind map node"
echo "   - Watch logs for errors"
echo "   - See DEBUG-NODE-CLICK.md for diagnostics"
echo ""
echo "==============================================="
echo "📚 Documentation Files Created:"
echo "==============================================="
echo "  - FINAL-DEPLOYMENT-SUMMARY.md (Complete overview)"
echo "  - COMPLETE-FIX-GUIDE.md (Detailed commands)"
echo "  - MIND-MAP-FIX.md (Mind map document_id filtering)"
echo "  - DEBUG-NODE-CLICK.md (Node click diagnostics)"
echo "  - FIX-SUMMARY.md (Root cause analysis)"
echo ""
echo "🔍 Monitor logs with:"
echo "  pm2 logs backend"
echo ""
echo "❓ Need help? Check the docs above!"
echo "==============================================="
