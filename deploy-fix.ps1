# PowerShell deployment script for entity extraction fix
# Run this from: c:\Users\JIPL\Desktop\audio-transcription

$serverUser = "jipl"
$serverIP = "35.209.138.158"
$serverPath = "/home/jipl/IntelliBooksStudio"

Write-Host "🔧 Entity Extraction Fix Deployment" -ForegroundColor Cyan
Write-Host ""

# Check if file exists
if (!(Test-Path "services\rag\src\graph_store\entity_extractor.py")) {
    Write-Host "❌ Error: entity_extractor.py not found!" -ForegroundColor Red
    exit 1
}

Write-Host "📋 Files to deploy:" -ForegroundColor Yellow
Write-Host "  - services/rag/src/graph_store/entity_extractor.py"
Write-Host ""

Write-Host "🚀 Deployment Steps:" -ForegroundColor Yellow
Write-Host "1. Backup current file on server"
Write-Host "2. Copy fixed file to server"
Write-Host "3. Restart backend service"
Write-Host "4. Monitor logs"
Write-Host ""

Write-Host "📝 Manual Deployment Instructions:" -ForegroundColor Green
Write-Host ""
Write-Host "Step 1: Backup (run on server)" -ForegroundColor Cyan
Write-Host "  ssh $serverUser@$serverIP" -ForegroundColor White
Write-Host "  cd $serverPath" -ForegroundColor White
Write-Host "  cp services/rag/src/graph_store/entity_extractor.py services/rag/src/graph_store/entity_extractor.py.backup" -ForegroundColor White
Write-Host ""

Write-Host "Step 2: Copy file (run from this directory)" -ForegroundColor Cyan
Write-Host "  scp services\rag\src\graph_store\entity_extractor.py ${serverUser}@${serverIP}:${serverPath}/services/rag/src/graph_store/" -ForegroundColor White
Write-Host ""

Write-Host "Step 3: Restart service (run on server)" -ForegroundColor Cyan
Write-Host "  ssh $serverUser@$serverIP" -ForegroundColor White
Write-Host "  cd $serverPath" -ForegroundColor White
Write-Host "  pm2 restart backend" -ForegroundColor White
Write-Host ""

Write-Host "Step 4: Monitor logs (run on server)" -ForegroundColor Cyan
Write-Host "  pm2 logs backend --lines 50" -ForegroundColor White
Write-Host ""

Write-Host "✨ Look for these success messages:" -ForegroundColor Green
Write-Host "  ✅ 'Using entity extraction with model=...'"
Write-Host "  ✅ 'JSON parsed successfully'"
Write-Host "  ✅ 'Extracted X entities and Y relationships'"
Write-Host ""

Write-Host "📖 Full deployment guide: DEPLOY-ENTITY-EXTRACTION-FIX.md" -ForegroundColor Yellow
Write-Host ""

# Optionally try automated deployment if SSH is configured
$deploy = Read-Host "Attempt automated deployment? (requires SSH keys) [y/N]"
if ($deploy -eq 'y' -or $deploy -eq 'Y') {
    Write-Host ""
    Write-Host "🚀 Starting automated deployment..." -ForegroundColor Cyan

    # Try SCP
    Write-Host "📦 Copying file to server..."
    scp "services\rag\src\graph_store\entity_extractor.py" "${serverUser}@${serverIP}:${serverPath}/services/rag/src/graph_store/"

    if ($LASTEXITCODE -eq 0) {
        Write-Host "✅ File copied successfully!" -ForegroundColor Green

        # Restart service
        Write-Host "🔄 Restarting backend service..."
        ssh "${serverUser}@${serverIP}" "cd $serverPath && pm2 restart backend"

        if ($LASTEXITCODE -eq 0) {
            Write-Host "✅ Service restarted!" -ForegroundColor Green
            Write-Host ""
            Write-Host "📋 Showing recent logs..." -ForegroundColor Cyan
            ssh "${serverUser}@${serverIP}" "pm2 logs backend --lines 30 --nostream"
        } else {
            Write-Host "❌ Failed to restart service" -ForegroundColor Red
        }
    } else {
        Write-Host "❌ Failed to copy file. Please follow manual steps above." -ForegroundColor Red
    }
} else {
    Write-Host "👍 Please follow the manual deployment steps above." -ForegroundColor Yellow
}
