#!/bin/bash
# Diagnostic script for backend services

echo "========================================"
echo "Backend Services Diagnostic Report"
echo "========================================"
echo ""

echo "1. PM2 Process Status"
echo "----------------------------------------"
pm2 list

echo ""
echo "2. Listening Ports (Expected: 8001, 8002, 8004, 8007, 8020)"
echo "----------------------------------------"
ss -tlnp | grep -E ':(8001|8002|8004|8005|8006|8007|8008|8016|8020)\s'

echo ""
echo "3. Recent Backend Errors (Last 100 lines)"
echo "----------------------------------------"
pm2 logs backend --lines 100 --nostream | grep -i "ERROR\|FATAL\|Exception\|Traceback" | tail -50

echo ""
echo "4. Service Startup Messages"
echo "----------------------------------------"
pm2 logs backend --lines 200 --nostream | grep -E "Starting|Started|Listening|Running on|Application startup"

echo ""
echo "5. Database Connection Errors"
echo "----------------------------------------"
pm2 logs backend --lines 100 --nostream | grep -i "database\|postgres\|connection" | grep -i "error\|fail\|refused" | tail -20

echo ""
echo "6. Port Conflicts"
echo "----------------------------------------"
pm2 logs backend --lines 100 --nostream | grep -i "address already in use\|port.*already\|EADDRINUSE" | tail -10

echo ""
echo "7. Import/Module Errors"
echo "----------------------------------------"
pm2 logs backend --lines 100 --nostream | grep -i "ImportError\|ModuleNotFoundError\|cannot import" | tail -10

echo ""
echo "8. Check if services are in restart loop"
echo "----------------------------------------"
pm2 list | grep -E "restart|errored"

echo ""
echo "========================================"
echo "Diagnostic Complete"
echo "========================================"
