#!/usr/bin/env node
/**
 * Script to run MCP services with selection or all at once
 * 
 * Usage:
 *   node scripts/run-mcp-services.js              - Interactive selection
 *   node scripts/run-mcp-services.js --all        - Run all MCP services
 *   node scripts/run-mcp-services.js github-mcp   - Run specific service(s)
 */

const { spawn } = require('child_process');
const readline = require('readline');
const fs = require('fs');
const path = require('path');

// Read ports.json
const portsPath = path.join(__dirname, '..', 'packages', 'core', 'ports.json');
const portsConfig = JSON.parse(fs.readFileSync(portsPath, 'utf8'));

// Get all MCP services from ports.json
const mcpServices = Object.keys(portsConfig.mcp || {}).sort();

if (mcpServices.length === 0) {
  console.error('❌ No MCP services found in ports.json');
  process.exit(1);
}

// Check command line arguments
const args = process.argv.slice(2);
const runAll = args.includes('--all') || args.includes('-a');
const specificServices = args.filter(arg => !arg.startsWith('--') && !arg.startsWith('-'));

/**
 * Ask user to select services
 */
function askForServices() {
  const rl = readline.createInterface({
    input: process.stdin,
    output: process.stdout,
  });

  return new Promise((resolve) => {
    console.log('\n📦 Available MCP Services:\n');
    
    mcpServices.forEach((service, index) => {
      const port = portsConfig.mcp[service];
      console.log(`  ${index + 1}. ${service.padEnd(25)} (port ${port})`);
    });
    
    console.log(`\n  ${mcpServices.length + 1}. All services`);
    console.log('\nEnter service numbers (comma-separated, e.g., 1,3,5) or press Enter to cancel:');
    
    rl.question('> ', (answer) => {
      rl.close();
      
      if (!answer.trim()) {
        resolve([]);
        return;
      }

      const selections = answer.split(',').map(s => s.trim());
      const selectedServices = [];

      for (const selection of selections) {
        const num = parseInt(selection);
        if (num === mcpServices.length + 1) {
          // Select all
          resolve(mcpServices);
          return;
        } else if (num >= 1 && num <= mcpServices.length) {
          selectedServices.push(mcpServices[num - 1]);
        } else {
          console.error(`⚠️  Invalid selection: ${selection}`);
        }
      }

      resolve(selectedServices);
    });
  });
}

/**
 * Main execution
 */
async function main() {
  let servicesToRun = [];

  if (runAll) {
    // Run all MCP services
    servicesToRun = mcpServices;
    console.log(`🚀 Starting all ${mcpServices.length} MCP services...\n`);
  } else if (specificServices.length > 0) {
    // Run specific services
    servicesToRun = specificServices.filter(service => mcpServices.includes(service));
    if (servicesToRun.length === 0) {
      console.error('❌ No valid MCP services specified');
      console.error(`Available services: ${mcpServices.join(', ')}`);
      process.exit(1);
    }
    console.log(`🚀 Starting ${servicesToRun.length} MCP service(s): ${servicesToRun.join(', ')}\n`);
  } else {
    // Interactive selection
    servicesToRun = await askForServices();
    if (servicesToRun.length === 0) {
      console.log('❌ No services selected');
      process.exit(0);
    }
    console.log(`\n🚀 Starting ${servicesToRun.length} MCP service(s): ${servicesToRun.join(', ')}\n`);
  }

  // Use concurrently to run all selected services
  const commands = servicesToRun.map(service => {
    return `node scripts/run-python-service.js ${service}`;
  });

  // Build concurrently command
  const concurrentlyArgs = [
    '--kill-others-on-fail=false',
    '--prefix', '{name}',
    '--prefix-colors', getColorsForServices(servicesToRun).join(','),
    ...commands.map((cmd, idx) => `"${cmd}"`),
  ];

  // Add names for better output
  const namesArg = servicesToRun.join(',');
  concurrentlyArgs.splice(1, 0, '-n', namesArg);

  console.log(`📦 Running ${servicesToRun.length} MCP service(s) concurrently...\n`);

  const concurrentlyProcess = spawn('npx', ['concurrently', ...concurrentlyArgs], {
    stdio: 'inherit',
    shell: true,
    cwd: path.join(__dirname, '..'),
  });

  concurrentlyProcess.on('error', (error) => {
    console.error('❌ Failed to start concurrently:', error.message);
    console.error('   Make sure concurrently is installed: pnpm install');
    process.exit(1);
  });

  concurrentlyProcess.on('exit', (code) => {
    process.exit(code || 0);
  });

  // Handle Ctrl+C gracefully
  process.on('SIGINT', () => {
    console.log('\n\n🛑 Stopping all MCP services...');
    concurrentlyProcess.kill('SIGINT');
    process.exit(0);
  });
}

/**
 * Get colors for services (for concurrently output)
 */
function getColorsForServices(services) {
  const colors = [
    'blue', 'cyan', 'green', 'yellow', 'magenta', 'red', 'brightGreen',
    'brightBlue', 'brightCyan', 'brightYellow', 'brightMagenta', 'brightRed',
  ];
  return services.map((service, index) => colors[index % colors.length]);
}

// Run main function
main().catch((error) => {
  console.error('❌ Unexpected error:', error);
  process.exit(1);
});
