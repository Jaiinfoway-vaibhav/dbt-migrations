#!/usr/bin/env node
/**
 * Helper script to run Python services using ports from ports.json
 * 
 * This script:
 * - Reads port configuration from packages/core/ports.json
 * - Automatically uses the correct port for each service
 * - Checks if port is available before starting
 * - Optionally kills existing process if port is in use
 * - Ensures ports are centrally managed
 * 
 * Usage: node scripts/run-python-service.js <service-name> [additional-args]
 * 
 * Note: Make sure your Python virtual environment is activated before running.
 */

const { spawn, execSync } = require('child_process');
const fs = require('fs');
const path = require('path');
const readline = require('readline');

// Read ports.json
const portsPath = path.join(__dirname, '..', 'packages', 'core', 'ports.json');
const portsConfig = JSON.parse(fs.readFileSync(portsPath, 'utf8'));

// Service name to module path mapping
// Use full path from workspace root: services.websocket.src.main:app
const serviceMap = {
  'websocket': 'services.websocket.src.main:app',
  'agents': 'services.agents.src.api.main:app',
  'rag': 'services.rag.src.api.main:app',
  'agent_factory': 'services.agent_factory.src.main:app',
  'mcp-gateway': 'services.mcp_gateway.src.main:app',
  'context-aggregator': 'services.context-aggregator.src.main:app',
  'daily-briefing': 'services.daily-briefing.src.main:app',
  'intelligence-engine': 'services.intelligence-engine.src.main:app',
  'knowledge-graph': 'services.knowledge-graph.main:app',
  'communication-service': 'services.communication-service.main:app',
  'migration': 'services.migration.src.main:app',
  'activity-hub': 'services.activity-hub.main:app',
  'gmail-mcp': 'services.mcp_servers.src.gmail_server:app',
  'github-mcp': 'services.mcp_servers.src.github_server:app',
  'slack-mcp': 'services.mcp_servers.src.slack_server:app',
  'teams-mcp': 'services.mcp_servers.src.teams_server:app',
  'zoom-mcp': 'services.mcp_servers.src.zoom_server:app',
  'clickup-mcp': 'services.mcp_servers.src.clickup_server:app',
  'notion-mcp': 'services.mcp_servers.src.notion_server:app',
  'jira-mcp': 'services.mcp_servers.src.jira_server:app',
  'drive-mcp': 'services.mcp_servers.src.drive_server:app',
  'azure-devops-mcp': 'services.mcp_servers.src.azure_devops_server:app',
  "zoho-mail-mcp": "services.mcp_servers.src.zoho_mail_server:app",
  "database-mcp": "services.mcp_servers.src.database_server:app",
};

// Get service name from command line
const serviceName = process.argv[2];

if (!serviceName) {
  console.error('Error: Service name is required');
  console.error('Usage: node scripts/run-python-service.js <service-name>');
  console.error('Available services:', Object.keys(serviceMap).join(', '));
  process.exit(1);
}

if (!serviceMap[serviceName]) {
  console.error(`Error: Unknown service "${serviceName}"`);
  console.error('Available services:', Object.keys(serviceMap).join(', '));
  process.exit(1);
}

// Get port from ports.json
// Check services first, then mcp services
let port = portsConfig.services[serviceName];
if (!port && portsConfig.mcp && portsConfig.mcp[serviceName]) {
  port = portsConfig.mcp[serviceName];
}

if (!port) {
  console.error(`Error: Port not found for service "${serviceName}" in ports.json`);
  console.error(`   Checked: services.${serviceName} and mcp.${serviceName}`);
  process.exit(1);
}

// Get module path
const modulePath = serviceMap[serviceName];

// Get additional arguments (like --reload)
const additionalArgs = process.argv.slice(3);

// Build uvicorn command
// Use --reload-dir to only watch the specific service directory instead of entire workspace
// This avoids inotify limit issues
const serviceDirMap = {
  'websocket': 'services/websocket',
  'agents': 'services/agents',
  'rag': 'services/rag',
  'agent_factory': 'services/agent_factory',
  'mcp-gateway': 'services/mcp_gateway',
  'context-aggregator': 'services/context-aggregator',
  'daily-briefing': 'services/daily-briefing',
  'intelligence-engine': 'services/intelligence-engine',
  'knowledge-graph': 'services/knowledge-graph',
  'communication-service': 'services/communication-service',
  'migration': 'services/migration',
  'activity-hub': 'services/activity-hub',
  'gmail-mcp': 'services/mcp-servers',
  'github-mcp': 'services/mcp-servers',
  'slack-mcp': 'services/mcp-servers',
  'teams-mcp': 'services/mcp-servers',
  'zoom-mcp': 'services/mcp-servers',
  'clickup-mcp': 'services/mcp-servers',
  'notion-mcp': 'services/mcp-servers',
  'jira-mcp': 'services/mcp-servers',
  'drive-mcp': 'services/mcp-servers',
  'azure-devops-mcp': 'services/mcp-servers',
  'zoho-mail-mcp': 'services/mcp-servers',
  'database-mcp': 'services/mcp-servers',
};

const serviceDir = serviceDirMap[serviceName] || 'services';

// Services that should skip hot reload (to avoid issues)
// On Windows, glob patterns in --reload-exclude get expanded by shell, causing issues
const skipReloadServices = ['rag', 'websocket', 'agents', 'agent_factory', 'mcp-gateway', 'context-aggregator', 'daily-briefing', 'intelligence-engine', 'knowledge-graph', 'communication-service', 'migration', 'activity-hub', 'gmail-mcp', 'github-mcp', 'slack-mcp', 'teams-mcp', 'zoom-mcp', 'clickup-mcp', 'notion-mcp', 'jira-mcp', 'drive-mcp', 'azure-devops-mcp', 'zoho-mail-mcp', 'database-mcp'];

// Build uvicorn command arguments
const args = [
  '-m',
  'uvicorn',
  modulePath,
  '--host',
  '0.0.0.0',
  '--port',
  port.toString(),
];

// Add reload options only if not in skip list
if (!skipReloadServices.includes(serviceName)) {
  // Build reload directories - watch the service directory and shared packages
  // Use relative paths from workspace root (where the script runs from)
  const reloadDirs = [
    '--reload-dir', serviceDir,
    '--reload-dir', 'packages/agent-framework',
    '--reload-dir', 'packages/core',
  ];

  // Also exclude common non-Python directories as backup
  const excludePatterns = [
    '--reload-exclude', '**/node_modules/**',
    '--reload-exclude', '**/__pycache__/**',
    '--reload-exclude', '**/*.pyc',
    '--reload-exclude', '**/*.pyo',
  ];

  args.push('--reload', ...reloadDirs, ...excludePatterns);
}

// Add any additional arguments
args.push(...additionalArgs);

/**
 * Find the correct Python executable
 * Priority: .venv Python > python3 > python
 */
function findPythonCommand() {
  const venvPython = process.platform === 'win32'
    ? path.join(__dirname, '..', '.venv', 'Scripts', 'python.exe')
    : path.join(__dirname, '..', '.venv', 'bin', 'python3');

  // Check if .venv exists and has Python
  if (fs.existsSync(venvPython)) {
    return venvPython;
  }

  // Fallback to system Python
  return process.platform === 'win32' ? 'python' : 'python3';
}

// Determine Python command
const pythonCmd = findPythonCommand();

/**
 * Check if a port is actually listening (not just open by a process)
 */
function checkPortInUse(port) {
  try {
    if (process.platform === 'win32') {
      // Windows: netstat -ano | findstr :PORT
      const result = execSync(`netstat -ano | findstr :${port}`, { encoding: 'utf8' });
      if (result.trim()) {
        // Parse PID from output (last column)
        const lines = result.trim().split('\n');
        for (const line of lines) {
          const parts = line.trim().split(/\s+/);
          // Check if it's LISTENING state
          if (parts.length > 1 && parts[1] === 'LISTENING') {
            const pid = parts[parts.length - 1];
            if (pid && !isNaN(pid) && pid !== '0') {
              return parseInt(pid);
            }
          }
        }
      }
    } else {
      // Linux/macOS: Check if port is actually listening
      // Use ss or netstat to check for LISTEN state
      try {
        // Try ss first (more modern)
        const ssResult = execSync(`ss -tlnp 2>/dev/null | grep :${port} | grep LISTEN`, { encoding: 'utf8' });
        if (ssResult.trim()) {
          // Extract PID from ss output
          const match = ssResult.match(/pid=(\d+)/);
          if (match && match[1]) {
            return parseInt(match[1]);
          }
        }
      } catch (e) {
        // Fall back to netstat
        try {
          const netstatResult = execSync(`netstat -tlnp 2>/dev/null | grep :${port} | grep LISTEN`, { encoding: 'utf8' });
          if (netstatResult.trim()) {
            // Extract PID from netstat output (last column before program name)
            const parts = netstatResult.trim().split(/\s+/);
            const pidPart = parts[parts.length - 1];
            const pidMatch = pidPart.match(/(\d+)\//);
            if (pidMatch && pidMatch[1]) {
              return parseInt(pidMatch[1]);
            }
          }
        } catch (e2) {
          // If both fail, try lsof as last resort but be more careful
          const lsofResult = execSync(`lsof -ti:${port} -sTCP:LISTEN 2>/dev/null`, { encoding: 'utf8' });
          if (lsofResult.trim()) {
            const pid = parseInt(lsofResult.trim().split('\n')[0]);
            if (!isNaN(pid)) {
              return pid;
            }
          }
        }
      }
    }
  } catch (error) {
    // Port is not in use (command returned error)
    return null;
  }
  return null;
}

/**
 * Kill a process by PID
 */
function killProcess(pid) {
  try {
    if (process.platform === 'win32') {
      execSync(`taskkill /F /PID ${pid}`, { stdio: 'ignore' });
    } else {
      execSync(`kill -9 ${pid}`, { stdio: 'ignore' });
    }
    return true;
  } catch (error) {
    return false;
  }
}

/**
 * Ask user for confirmation
 */
function askQuestion(question) {
  const rl = readline.createInterface({
    input: process.stdin,
    output: process.stdout,
  });

  return new Promise((resolve) => {
    rl.question(question, (answer) => {
      rl.close();
      resolve(answer.toLowerCase().trim());
    });
  });
}

/**
 * Main execution
 */
async function main() {
  // Check if port is in use
  const existingPid = checkPortInUse(port);

  if (existingPid) {
    console.warn(`⚠️  Port ${port} is already in use by process ${existingPid}`);
    
    try {
      // Try to get process name for better UX
      let processName = 'unknown process';
      if (process.platform === 'win32') {
        try {
          const tasklist = execSync(`tasklist /FI "PID eq ${existingPid}" /FO CSV /NH`, { encoding: 'utf8' });
          if (tasklist.trim()) {
            const parts = tasklist.split(',');
            if (parts.length > 0) {
              processName = parts[0].replace(/"/g, '');
            }
          }
        } catch (e) {
          // Ignore errors getting process name
        }
      } else {
        try {
          processName = execSync(`ps -p ${existingPid} -o comm=`, { encoding: 'utf8' }).trim();
        } catch (e) {
          // Ignore errors getting process name
        }
      }

      console.log(`   Process: ${processName} (PID: ${existingPid})`);
      console.log(`\n🛑 Auto-killing process ${existingPid} to free port ${port}...`);
      
      if (killProcess(existingPid)) {
        console.log(`✅ Process killed successfully`);
        // Wait a moment for port to be released
        await new Promise(resolve => setTimeout(resolve, 1000));
      } else {
        console.error(`❌ Failed to kill process ${existingPid}`);
        console.error(`   Please kill it manually and try again`);
        process.exit(1);
      }
    } catch (error) {
      console.error(`❌ Error checking/killing process:`, error.message);
      process.exit(1);
    }
  }

  // Start the service
  console.log(`\n🚀 Starting ${serviceName} service on port ${port}...`);
  console.log(`📦 Module: ${modulePath}`);
  
  // Show if using venv or system Python
  const isVenv = pythonCmd.includes('.venv');
  if (isVenv) {
    console.log(`🐍 Using Python from virtual environment`);
  } else {
    console.warn(`⚠️  Using system Python (consider activating .venv)`);
  }
  console.log(`🔧 Command: ${pythonCmd} ${args.join(' ')}\n`);

  // Set up environment variables
  const env = { ...process.env };
  
  // Add workspace root to PYTHONPATH so imports work
  // This allows Python to find 'services' as a top-level package
  const workspaceRoot = path.join(__dirname, '..');
  if (env.PYTHONPATH) {
    // Use platform-specific path separator
    const separator = process.platform === 'win32' ? ';' : ':';
    env.PYTHONPATH = `${workspaceRoot}${separator}${env.PYTHONPATH}`;
  } else {
    env.PYTHONPATH = workspaceRoot;
  }

  // Spawn Python process
  // Use 'inherit' for stdio so output goes directly to terminal
  const pythonProcess = spawn(pythonCmd, args, {
    stdio: 'inherit',
    shell: false,
    env: env,
    cwd: workspaceRoot, // Set working directory to workspace root
    detached: false, // Keep attached to parent process
  });

  pythonProcess.on('error', (error) => {
    console.error(`\n❌ Failed to start ${serviceName} service:`, error.message);
    if (error.code === 'ENOENT') {
      if (pythonCmd.includes('.venv')) {
        console.error(`   Virtual environment Python not found at: ${pythonCmd}`);
        console.error(`   Please run: ./scripts/setup-python-services.sh`);
        console.error(`   Or create virtual environment: python3 -m venv .venv`);
      } else {
        console.error(`   Python not found. Make sure Python is installed and in your PATH.`);
        console.error(`   On Linux/macOS, try: python3`);
        console.error(`   On Windows, try: python`);
      }
    }
    process.exit(1);
  });

  pythonProcess.on('exit', (code) => {
    if (code !== 0 && code !== null) {
      console.error(`\n❌ ${serviceName} service exited with code ${code}`);
    }
    process.exit(code || 0);
  });

  // Handle Ctrl+C gracefully
  process.on('SIGINT', () => {
    console.log(`\n\n🛑 Stopping ${serviceName} service...`);
    pythonProcess.kill('SIGINT');
    process.exit(0);
  });
}

// Run main function
main().catch((error) => {
  console.error('❌ Unexpected error:', error);
  process.exit(1);
});

