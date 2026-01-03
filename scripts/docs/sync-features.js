#!/usr/bin/env node
/**
 * Documentation Sync Script
 * Automatically detects new features and updates documentation
 */

const fs = require('fs');
const path = require('path');
const { execSync } = require('child_process');

const CONFIG = {
  docsDir: path.join(__dirname, '../../docs/docusaurus/docs'),
  homepageFile: path.join(__dirname, '../../docs/docusaurus/src/pages/index.tsx'),
  packageDirs: [
    path.join(__dirname, '../../apps'),
    path.join(__dirname, '../../services'),
    path.join(__dirname, '../../packages'),
    path.join(__dirname, '../../mcp-servers'),
  ],
};

/**
 * Scan package.json files to detect services
 */
function scanServices() {
  const services = [];

  CONFIG.packageDirs.forEach((dir) => {
    if (!fs.existsSync(dir)) return;

    const subdirs = fs.readdirSync(dir, { withFileTypes: true });

    subdirs.forEach((subdir) => {
      if (!subdir.isDirectory()) return;

      const packageJsonPath = path.join(dir, subdir.name, 'package.json');

      if (fs.existsSync(packageJsonPath)) {
        try {
          const packageJson = JSON.parse(fs.readFileSync(packageJsonPath, 'utf-8'));

          services.push({
            name: packageJson.name || subdir.name,
            version: packageJson.version || '1.0.0',
            description: packageJson.description || '',
            path: path.join(dir, subdir.name),
            type: path.basename(dir),
          });
        } catch (error) {
          console.warn(`⚠️  Error reading ${packageJsonPath}:`, error.message);
        }
      }
    });
  });

  return services;
}

/**
 * Scan Python services
 */
function scanPythonServices() {
  const pythonServices = [];
  const servicesDirs = [
    path.join(__dirname, '../../services'),
    path.join(__dirname, '../../mcp-servers'),
  ];

  servicesDirs.forEach((dir) => {
    if (!fs.existsSync(dir)) return;

    const subdirs = fs.readdirSync(dir, { withFileTypes: true });

    subdirs.forEach((subdir) => {
      if (!subdir.isDirectory()) return;

      const requirementsPath = path.join(dir, subdir.name, 'requirements.txt');
      const pyprojectPath = path.join(dir, subdir.name, 'pyproject.toml');

      if (fs.existsSync(requirementsPath) || fs.existsSync(pyprojectPath)) {
        pythonServices.push({
          name: subdir.name,
          path: path.join(dir, subdir.name),
          type: path.basename(dir),
          isPython: true,
        });
      }
    });
  });

  return pythonServices;
}

/**
 * Detect MCP servers from mcp-servers directory
 */
function detectMCPServers() {
  const mcpServersDir = path.join(__dirname, '../../mcp-servers');

  if (!fs.existsSync(mcpServersDir)) {
    return [];
  }

  const servers = fs.readdirSync(mcpServersDir, { withFileTypes: true })
    .filter((dirent) => dirent.isDirectory())
    .map((dirent) => {
      const serverPath = path.join(mcpServersDir, dirent.name);
      const packageJsonPath = path.join(serverPath, 'package.json');

      let description = '';
      if (fs.existsSync(packageJsonPath)) {
        try {
          const packageJson = JSON.parse(fs.readFileSync(packageJsonPath, 'utf-8'));
          description = packageJson.description || '';
        } catch (error) {
          // Ignore
        }
      }

      return {
        name: dirent.name,
        path: serverPath,
        description,
      };
    });

  return servers;
}

/**
 * Count Docker services from docker-compose
 */
function countDockerServices() {
  const dockerComposePath = path.join(__dirname, '../../infrastructure/docker/docker-compose.yml');

  if (!fs.existsSync(dockerComposePath)) {
    return 0;
  }

  try {
    const composeContent = fs.readFileSync(dockerComposePath, 'utf-8');
    const serviceMatches = composeContent.match(/^\s{2}[a-z0-9-_]+:/gm);
    return serviceMatches ? serviceMatches.length : 0;
  } catch (error) {
    console.warn('⚠️  Error reading docker-compose.yml:', error.message);
    return 0;
  }
}

/**
 * Generate feature summary
 */
function generateFeatureSummary() {
  console.log('🔍 Scanning project for features...\n');

  const jsServices = scanServices();
  const pythonServices = scanPythonServices();
  const mcpServers = detectMCPServers();
  const dockerServices = countDockerServices();

  const summary = {
    timestamp: new Date().toISOString(),
    services: {
      javascript: jsServices,
      python: pythonServices,
      total: jsServices.length + pythonServices.length,
    },
    mcpServers: {
      list: mcpServers,
      count: mcpServers.length,
    },
    infrastructure: {
      dockerServices,
    },
  };

  console.log(`📦 Found ${summary.services.total} services:`);
  console.log(`   - ${jsServices.length} JavaScript/TypeScript services`);
  console.log(`   - ${pythonServices.length} Python services`);
  console.log(`\n🔌 MCP Servers: ${summary.mcpServers.count}`);
  console.log(`\n🐳 Docker Services: ${dockerServices}`);

  return summary;
}

/**
 * Check if homepage needs MCP count update
 */
function checkHomepageSync(mcpCount) {
  if (!fs.existsSync(CONFIG.homepageFile)) {
    console.warn('⚠️  Homepage file not found');
    return false;
  }

  const content = fs.readFileSync(CONFIG.homepageFile, 'utf-8');
  const currentCount = content.match(/(\d+)\+?\s*MCP\s+Integrations/i);

  if (!currentCount) {
    console.log('⚠️  Could not find MCP count in homepage');
    return false;
  }

  const count = parseInt(currentCount[1], 10);

  if (count !== mcpCount) {
    console.log(`\n⚠️  MCP count mismatch!`);
    console.log(`   Homepage shows: ${count}`);
    console.log(`   Actual count: ${mcpCount}`);
    console.log(`\n💡 Consider updating the homepage to reflect the current count`);
    return false;
  }

  console.log(`\n✅ Homepage MCP count is up to date (${mcpCount})`);
  return true;
}

/**
 * Generate markdown report
 */
function generateMarkdownReport(summary) {
  const reportPath = path.join(CONFIG.docsDir, 'project-structure.md');

  let markdown = `---
sidebar_position: 2
---

# Project Structure

> Last updated: ${new Date().toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric' })}

This document provides an overview of the Intellibooks Studio project structure.

## Services Overview

Total services: **${summary.services.total}**

### JavaScript/TypeScript Services

${summary.services.javascript.map((svc) => `- **${svc.name}** - ${svc.description || 'No description'}`).join('\n')}

### Python Services

${summary.services.python.map((svc) => `- **${svc.name}** (${svc.type})`).join('\n')}

## MCP Servers

Total MCP servers: **${summary.mcpServers.count}**

${summary.mcpServers.list.map((srv) => `- **${srv.name}** ${srv.description ? `- ${srv.description}` : ''}`).join('\n')}

## Infrastructure

- Docker services: **${summary.infrastructure.dockerServices}**

---

*Auto-generated on ${new Date().toISOString()}*
`;

  fs.writeFileSync(reportPath, markdown, 'utf-8');
  console.log(`\n📝 Project structure report saved to: ${reportPath}`);
}

/**
 * Main execution
 */
function main() {
  console.log('🚀 Starting documentation sync...\n');

  const summary = generateFeatureSummary();

  // Check homepage sync
  checkHomepageSync(summary.mcpServers.count);

  // Generate report
  generateMarkdownReport(summary);

  console.log('\n✨ Documentation sync complete!\n');
}

// Run if executed directly
if (require.main === module) {
  main();
}

module.exports = {
  scanServices,
  scanPythonServices,
  detectMCPServers,
  generateFeatureSummary,
};
