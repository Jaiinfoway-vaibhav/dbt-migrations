#!/usr/bin/env node

/**
 * Open-Source MCP Servers Installer
 * 
 * Installs official and community MCP server packages for use
 * with the MCP Gateway's process manager.
 * 
 * Usage:
 *   node scripts/install-open-source-mcps.js [--all] [--official] [--server <name>]
 */

const { execSync } = require('child_process');
const path = require('path');

// Official MCP Server packages
const OFFICIAL_PACKAGES = [
  '@modelcontextprotocol/server-postgres',
  '@modelcontextprotocol/server-sqlite',
  '@modelcontextprotocol/server-filesystem',
  '@modelcontextprotocol/server-brave-search',
  '@modelcontextprotocol/server-fetch',
  '@modelcontextprotocol/server-puppeteer',
  '@modelcontextprotocol/server-memory',
  '@modelcontextprotocol/server-sequentialthinking',
  '@modelcontextprotocol/server-gdrive',
  '@modelcontextprotocol/server-google-maps',
  '@modelcontextprotocol/server-sentry',
  '@modelcontextprotocol/server-github',
  '@modelcontextprotocol/server-gitlab',
  '@modelcontextprotocol/server-slack',
  '@modelcontextprotocol/server-everything',
];

// Community MCP Server packages
const COMMUNITY_PACKAGES = [
  '@notionhq/mcp-server-notion',
];

const ALL_PACKAGES = [...OFFICIAL_PACKAGES, ...COMMUNITY_PACKAGES];

function log(message) {
  console.log(`\x1b[36m[MCP Installer]\x1b[0m ${message}`);
}

function success(message) {
  console.log(`\x1b[32m✓\x1b[0m ${message}`);
}

function error(message) {
  console.log(`\x1b[31m✗\x1b[0m ${message}`);
}

function warning(message) {
  console.log(`\x1b[33m⚠\x1b[0m ${message}`);
}

function installPackage(pkg) {
  try {
    log(`Installing ${pkg}...`);
    // Use npm with global flag to make npx work
    execSync(`npm install -g ${pkg}`, { 
      stdio: 'inherit',
      cwd: path.join(__dirname, '..')
    });
    success(`Installed ${pkg}`);
    return true;
  } catch (err) {
    error(`Failed to install ${pkg}: ${err.message}`);
    return false;
  }
}

function checkPackage(pkg) {
  try {
    execSync(`npm list -g ${pkg}`, { stdio: 'pipe' });
    return true;
  } catch {
    return false;
  }
}

function main() {
  const args = process.argv.slice(2);
  
  log('Open-Source MCP Servers Installer');
  log('==================================\n');

  let packagesToInstall = [];

  if (args.includes('--all')) {
    packagesToInstall = ALL_PACKAGES;
  } else if (args.includes('--official')) {
    packagesToInstall = OFFICIAL_PACKAGES;
  } else if (args.includes('--server')) {
    const serverIndex = args.indexOf('--server');
    const serverName = args[serverIndex + 1];
    if (!serverName) {
      error('Please specify a server name after --server');
      process.exit(1);
    }
    
    const pkg = ALL_PACKAGES.find(p => p.includes(serverName));
    if (!pkg) {
      error(`Server "${serverName}" not found. Available servers:`);
      ALL_PACKAGES.forEach(p => console.log(`  - ${p}`));
      process.exit(1);
    }
    packagesToInstall = [pkg];
  } else {
    // Default: install core official packages
    log('Installing core MCP servers (use --all for all packages)\n');
    packagesToInstall = [
      '@modelcontextprotocol/server-postgres',
      '@modelcontextprotocol/server-filesystem',
      '@modelcontextprotocol/server-fetch',
      '@modelcontextprotocol/server-memory',
    ];
  }

  log(`Will install ${packagesToInstall.length} packages:\n`);
  packagesToInstall.forEach(pkg => console.log(`  - ${pkg}`));
  console.log('');

  let installed = 0;
  let skipped = 0;
  let failed = 0;

  for (const pkg of packagesToInstall) {
    if (checkPackage(pkg)) {
      warning(`${pkg} already installed, skipping`);
      skipped++;
      continue;
    }

    if (installPackage(pkg)) {
      installed++;
    } else {
      failed++;
    }
  }

  console.log('\n' + '='.repeat(50));
  log('Installation Summary:');
  success(`Installed: ${installed}`);
  if (skipped > 0) warning(`Skipped (already installed): ${skipped}`);
  if (failed > 0) error(`Failed: ${failed}`);
  
  if (failed === 0) {
    log('\nAll MCP servers installed successfully!');
    log('You can now use them via the MCP Gateway or with npx directly.\n');
    log('Example usage:');
    console.log('  npx -y @modelcontextprotocol/server-postgres');
    console.log('  npx -y @modelcontextprotocol/server-filesystem /path/to/dir');
  } else {
    warning('\nSome packages failed to install. Check the errors above.');
  }
}

main();

