#!/bin/bash
# Run this on the SERVER to verify backend code is up to date

echo "=============================================="
echo "🔍 Backend Code Verification"
echo "=============================================="
echo ""

cd /home/Lenovo/IntelliBooksStudio

echo "1. Current branch and latest commit:"
git branch
git log -1 --oneline
echo ""

echo "2. Check if FORCE mode exists in backend:"
grep -n "FORCE MODE" services/rag/src/api/main.py | head -2
echo ""

echo "3. Check if clear_knowledge_base has force parameter:"
grep -A2 "async def clear_knowledge_base" services/rag/src/api/main.py | head -8
echo ""

echo "4. Check if KnowledgeGraphRequest has document_id:"
grep -A1 "class KnowledgeGraphRequest" services/rag/src/api/main.py | head -5
echo ""

echo "5. Check if Neo4j has clear_all method:"
grep -n "async def clear_all" services/rag/src/graph_store/neo4j_store.py
echo ""

echo "6. Check current git commit for main.py:"
git log -1 --oneline services/rag/src/api/main.py
echo ""

echo "=============================================="
echo "Expected Results:"
echo "=============================================="
echo "1. Branch: feature/mcp-rag-infra-ui-devsecops"
echo "2. FORCE MODE: Should show lines with FORCE MODE logging"
echo "3. force parameter: Should be in function signature"
echo "4. document_id: Should be in KnowledgeGraphRequest model"
echo "5. clear_all: Should exist (line ~749)"
echo "6. Latest commit: Should be b147518 or newer"
echo ""
echo "If any of these are missing, run:"
echo "  git pull origin feature/mcp-rag-infra-ui-devsecops"
echo "  pm2 restart backend"
echo "=============================================="
