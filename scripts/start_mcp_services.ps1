# Start All MCP Services
# ======================
# This script starts the MCP Gateway and all MCP servers for proper integration flow.
#
# Architecture:
#   Agent → MCP Gateway (8005) → MCP Servers → Nango → Gmail/Slack/GitHub/etc.
#
# Services:
#   - MCP Gateway:     http://localhost:8005  (routes to MCP servers)
#   - Gmail MCP:       http://localhost:8771  
#   - GitHub MCP:      http://localhost:8772
#   - Slack MCP:       http://localhost:8773
#   - Zoom MCP:        http://localhost:8775
#   - ClickUp MCP:     http://localhost:8776
#   - Zoho Mail MCP:   http://localhost:8781
#   - Database MCP:    http://localhost:8010

Write-Host "🚀 Starting MCP Services" -ForegroundColor Cyan
Write-Host "========================" -ForegroundColor Cyan

# Navigate to project root
$projectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
if (-not (Test-Path $projectRoot)) {
    $projectRoot = Get-Location
}
Set-Location $projectRoot

# Check for virtual environment
$venvPath = Join-Path $projectRoot ".venv"
if (Test-Path (Join-Path $venvPath "Scripts\Activate.ps1")) {
    Write-Host "📦 Activating virtual environment..." -ForegroundColor Yellow
    & (Join-Path $venvPath "Scripts\Activate.ps1")
}

# Function to start a service in background
function Start-MCPService {
    param (
        [string]$Name,
        [string]$Module,
        [int]$Port,
        [string]$EnvVar
    )
    
    Write-Host "  🔧 Starting $Name on port $Port..." -ForegroundColor Gray
    
    # Set environment variable for port
    $env:PORT = $Port
    
    # Start the service
    Start-Process -FilePath "python" `
        -ArgumentList "-m", $Module `
        -WindowStyle Hidden `
        -PassThru | Out-Null
    
    Start-Sleep -Milliseconds 500
}

# Kill any existing MCP processes
Write-Host "`n🔄 Stopping any existing MCP processes..." -ForegroundColor Yellow
Get-Process -Name "python" -ErrorAction SilentlyContinue | Where-Object {
    $_.Path -like "*mcp*"
} | Stop-Process -Force -ErrorAction SilentlyContinue

Write-Host "`n📡 Starting MCP Gateway..." -ForegroundColor Green
Start-Process -FilePath "python" `
    -ArgumentList "-m", "uvicorn", "services.mcp_gateway.src.main:app", "--host", "0.0.0.0", "--port", "8005" `
    -WorkingDirectory $projectRoot `
    -WindowStyle Hidden

Start-Sleep -Seconds 2

Write-Host "📧 Starting Gmail MCP Server..." -ForegroundColor Green
Start-Process -FilePath "python" `
    -ArgumentList "-m", "uvicorn", "services.mcp_servers.src.gmail_server:app", "--host", "0.0.0.0", "--port", "8771" `
    -WorkingDirectory $projectRoot `
    -WindowStyle Hidden

Write-Host "📂 Starting GitHub MCP Server..." -ForegroundColor Green
Start-Process -FilePath "python" `
    -ArgumentList "-m", "uvicorn", "services.mcp_servers.src.github_server:app", "--host", "0.0.0.0", "--port", "8772" `
    -WorkingDirectory $projectRoot `
    -WindowStyle Hidden

Write-Host "💬 Starting Slack MCP Server..." -ForegroundColor Green
Start-Process -FilePath "python" `
    -ArgumentList "-m", "uvicorn", "services.mcp_servers.src.slack_server:app", "--host", "0.0.0.0", "--port", "8773" `
    -WorkingDirectory $projectRoot `
    -WindowStyle Hidden

Write-Host "🎥 Starting Zoom MCP Server..." -ForegroundColor Green
Start-Process -FilePath "python" `
    -ArgumentList "-m", "uvicorn", "services.mcp_servers.src.zoom_server:app", "--host", "0.0.0.0", "--port", "8775" `
    -WorkingDirectory $projectRoot `
    -WindowStyle Hidden

Write-Host "✅ Starting ClickUp MCP Server..." -ForegroundColor Green
Start-Process -FilePath "python" `
    -ArgumentList "-m", "uvicorn", "services.mcp_servers.src.clickup_server:app", "--host", "0.0.0.0", "--port", "8776" `
    -WorkingDirectory $projectRoot `
    -WindowStyle Hidden

Write-Host "📨 Starting Zoho Mail MCP Server..." -ForegroundColor Green
Start-Process -FilePath "python" `
    -ArgumentList "-m", "uvicorn", "services.mcp_servers.src.zoho_mail_server:app", "--host", "0.0.0.0", "--port", "8781" `
    -WorkingDirectory $projectRoot `
    -WindowStyle Hidden

Write-Host "🗄️ Starting Database MCP Server..." -ForegroundColor Green
Start-Process -FilePath "python" `
    -ArgumentList "-m", "uvicorn", "services.mcp_servers.src.database_server:app", "--host", "0.0.0.0", "--port", "8010" `
    -WorkingDirectory $projectRoot `
    -WindowStyle Hidden

Write-Host "`n✅ All MCP services started!" -ForegroundColor Green
Write-Host ""
Write-Host "📋 Service URLs:" -ForegroundColor Cyan
Write-Host "   MCP Gateway:    http://localhost:8005" -ForegroundColor White
Write-Host "   Gmail MCP:      http://localhost:8771" -ForegroundColor White
Write-Host "   GitHub MCP:     http://localhost:8772" -ForegroundColor White
Write-Host "   Slack MCP:      http://localhost:8773" -ForegroundColor White
Write-Host "   Zoom MCP:       http://localhost:8775" -ForegroundColor White
Write-Host "   ClickUp MCP:    http://localhost:8776" -ForegroundColor White
Write-Host "   Zoho Mail MCP:  http://localhost:8781" -ForegroundColor White
Write-Host "   Database MCP:   http://localhost:8010" -ForegroundColor White
Write-Host ""
Write-Host "🔍 Check gateway health: curl http://localhost:8005/health" -ForegroundColor Yellow
Write-Host "📝 List all tools: curl http://localhost:8005/api/mcp/tools" -ForegroundColor Yellow

