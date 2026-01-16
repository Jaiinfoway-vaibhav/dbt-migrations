#!/bin/bash
set -e

echo "🔧 Deploying entity extraction fixes..."

# Copy fixed entity extractor to server
echo "📦 Copying updated entity_extractor.py to server..."
scp services/rag/src/graph_store/entity_extractor.py jipl@35.209.138.158:/home/jipl/IntelliBooksStudio/services/rag/src/graph_store/

echo "🔄 Restarting RAG service on server..."
ssh jipl@35.209.138.158 "cd /home/jipl/IntelliBooksStudio && pm2 restart backend"

echo "⏳ Waiting for service to restart..."
sleep 5

echo "✅ Entity extraction fixes deployed!"
echo ""
echo "📋 To test:"
echo "1. Upload a document and check PM2 logs for detailed JSON parsing info"
echo "2. Try chatting with a mind map node"
echo ""
echo "View logs: ssh jipl@35.209.138.158 'pm2 logs backend --lines 100'"

