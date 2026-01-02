#!/usr/bin/env node
/**
 * Auto-changelog generator for Docusaurus
 * Generates changelog entries from git commits and project changes
 */

const { execSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const DOCS_DIR = path.join(__dirname, '../../docs/docusaurus/docs/changelog');
const DATE_FORMAT = new Date().toISOString().split('T')[0];

/**
 * Get git commits since last changelog
 */
function getRecentCommits(since = '1 day ago') {
  try {
    const commits = execSync(
      `git log --since="${since}" --pretty=format:"%h|%s|%an|%ad" --date=short`,
      { encoding: 'utf-8' }
    );

    if (!commits.trim()) {
      return [];
    }

    return commits
      .split('\n')
      .filter(Boolean)
      .map((line) => {
        const [hash, subject, author, date] = line.split('|');
        return { hash, subject, author, date };
      });
  } catch (error) {
    console.error('Error fetching git commits:', error.message);
    return [];
  }
}

/**
 * Get changed files from recent commits
 */
function getChangedFiles(since = '1 day ago') {
  try {
    const files = execSync(
      `git log --since="${since}" --name-only --pretty=format: | sort | uniq`,
      { encoding: 'utf-8' }
    );

    return files.split('\n').filter(Boolean);
  } catch (error) {
    console.error('Error fetching changed files:', error.message);
    return [];
  }
}

/**
 * Categorize commits by type
 */
function categorizeCommits(commits) {
  const categories = {
    features: [],
    fixes: [],
    docs: [],
    chore: [],
    refactor: [],
    performance: [],
    tests: [],
    infrastructure: [],
    other: [],
  };

  commits.forEach((commit) => {
    const subject = commit.subject.toLowerCase();

    if (subject.match(/^(feat|feature|add)/)) {
      categories.features.push(commit);
    } else if (subject.match(/^(fix|bugfix|patch)/)) {
      categories.fixes.push(commit);
    } else if (subject.match(/^(docs|documentation)/)) {
      categories.docs.push(commit);
    } else if (subject.match(/^(chore|build|ci)/)) {
      categories.chore.push(commit);
    } else if (subject.match(/^(refactor|clean|improve)/)) {
      categories.refactor.push(commit);
    } else if (subject.match(/^(perf|performance|optimize)/)) {
      categories.performance.push(commit);
    } else if (subject.match(/^(test|tests)/)) {
      categories.tests.push(commit);
    } else if (subject.match(/^(docker|infra|deploy|k8s)/)) {
      categories.infrastructure.push(commit);
    } else {
      categories.other.push(commit);
    }
  });

  return categories;
}

/**
 * Analyze changed files for affected services
 */
function analyzeChangedFiles(files) {
  const services = new Set();
  const technologies = new Set();

  files.forEach((file) => {
    // Identify services
    if (file.includes('apps/ui/')) services.add('UI');
    if (file.includes('services/rag/')) services.add('RAG Service');
    if (file.includes('services/websocket/')) services.add('WebSocket');
    if (file.includes('services/mcp-gateway/')) services.add('MCP Gateway');
    if (file.includes('services/context-aggregator/')) services.add('Context Aggregator');
    if (file.includes('services/agent-factory/')) services.add('Agent Factory');
    if (file.includes('mcp-servers/')) services.add('MCP Servers');
    if (file.includes('docs/docusaurus/')) services.add('Documentation');

    // Identify technologies
    if (file.endsWith('.py')) technologies.add('Python');
    if (file.endsWith('.ts') || file.endsWith('.tsx')) technologies.add('TypeScript');
    if (file.includes('docker')) technologies.add('Docker');
    if (file.includes('airflow')) technologies.add('Airflow');
    if (file.includes('.sql') || file.includes('alembic')) technologies.add('Database');
  });

  return { services: Array.from(services), technologies: Array.from(technologies) };
}

/**
 * Generate markdown changelog
 */
function generateChangelog(commits, changedFiles, options = {}) {
  const { date = DATE_FORMAT, title = null } = options;
  const categories = categorizeCommits(commits);
  const analysis = analyzeChangedFiles(changedFiles);

  let markdown = `---
sidebar_position: 1
---

# ${title || `Changes - ${date}`}

> **Date**: ${new Date().toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric' })}
>
> **Affected Services**: ${analysis.services.length > 0 ? analysis.services.join(', ') : 'None'}
>
> **Technologies**: ${analysis.technologies.length > 0 ? analysis.technologies.join(', ') : 'None'}

---

`;

  // Features
  if (categories.features.length > 0) {
    markdown += `## ✨ New Features\n\n`;
    categories.features.forEach((commit) => {
      markdown += `- ${commit.subject} [\`${commit.hash}\`]\n`;
    });
    markdown += '\n';
  }

  // Bug Fixes
  if (categories.fixes.length > 0) {
    markdown += `## 🐛 Bug Fixes\n\n`;
    categories.fixes.forEach((commit) => {
      markdown += `- ${commit.subject} [\`${commit.hash}\`]\n`;
    });
    markdown += '\n';
  }

  // Performance Improvements
  if (categories.performance.length > 0) {
    markdown += `## ⚡ Performance Improvements\n\n`;
    categories.performance.forEach((commit) => {
      markdown += `- ${commit.subject} [\`${commit.hash}\`]\n`;
    });
    markdown += '\n';
  }

  // Refactoring
  if (categories.refactor.length > 0) {
    markdown += `## ♻️ Refactoring\n\n`;
    categories.refactor.forEach((commit) => {
      markdown += `- ${commit.subject} [\`${commit.hash}\`]\n`;
    });
    markdown += '\n';
  }

  // Infrastructure
  if (categories.infrastructure.length > 0) {
    markdown += `## 🏗️ Infrastructure\n\n`;
    categories.infrastructure.forEach((commit) => {
      markdown += `- ${commit.subject} [\`${commit.hash}\`]\n`;
    });
    markdown += '\n';
  }

  // Tests
  if (categories.tests.length > 0) {
    markdown += `## 🧪 Tests\n\n`;
    categories.tests.forEach((commit) => {
      markdown += `- ${commit.subject} [\`${commit.hash}\`]\n`;
    });
    markdown += '\n';
  }

  // Documentation
  if (categories.docs.length > 0) {
    markdown += `## 📚 Documentation\n\n`;
    categories.docs.forEach((commit) => {
      markdown += `- ${commit.subject} [\`${commit.hash}\`]\n`;
    });
    markdown += '\n';
  }

  // Other/Chore
  if (categories.chore.length > 0 || categories.other.length > 0) {
    markdown += `## 🔧 Maintenance & Other Changes\n\n`;
    [...categories.chore, ...categories.other].forEach((commit) => {
      markdown += `- ${commit.subject} [\`${commit.hash}\`]\n`;
    });
    markdown += '\n';
  }

  // Changed Files Summary
  if (changedFiles.length > 0) {
    markdown += `## 📁 Files Changed\n\n`;
    markdown += `Total files modified: **${changedFiles.length}**\n\n`;

    const topFiles = changedFiles.slice(0, 10);
    if (topFiles.length > 0) {
      markdown += `<details>\n<summary>View top ${topFiles.length} changed files</summary>\n\n`;
      topFiles.forEach((file) => {
        markdown += `- \`${file}\`\n`;
      });
      markdown += `\n</details>\n\n`;
    }
  }

  markdown += `---\n\n`;
  markdown += `*This changelog was automatically generated on ${new Date().toISOString()}*\n`;

  return markdown;
}

/**
 * Save changelog to file
 */
function saveChangelog(content, filename) {
  if (!fs.existsSync(DOCS_DIR)) {
    fs.mkdirSync(DOCS_DIR, { recursive: true });
  }

  const filepath = path.join(DOCS_DIR, filename);
  fs.writeFileSync(filepath, content, 'utf-8');
  console.log(`✅ Changelog saved to: ${filepath}`);
  return filepath;
}

/**
 * Update sidebar to include new changelog
 */
function updateSidebar(filename) {
  const sidebarPath = path.join(__dirname, '../../docs/docusaurus/sidebars.ts');

  if (!fs.existsSync(sidebarPath)) {
    console.warn('⚠️  Sidebar file not found. Skipping sidebar update.');
    return;
  }

  const changelogId = filename.replace('.md', '');
  console.log(`📝 Remember to add 'changelog/${changelogId}' to sidebars.ts manually if needed`);
}

/**
 * Main execution
 */
function main() {
  const args = process.argv.slice(2);
  const since = args[0] || '1 day ago';
  const customTitle = args[1] || null;

  console.log(`🔍 Fetching commits since: ${since}\n`);

  const commits = getRecentCommits(since);
  const changedFiles = getChangedFiles(since);

  if (commits.length === 0) {
    console.log('ℹ️  No commits found in the specified time range.');
    return;
  }

  console.log(`📊 Found ${commits.length} commits affecting ${changedFiles.length} files\n`);

  const filename = `${DATE_FORMAT}.md`;
  const content = generateChangelog(commits, changedFiles, { title: customTitle });

  saveChangelog(content, filename);
  updateSidebar(filename);

  console.log('\n✨ Changelog generation complete!\n');
}

// Run if executed directly
if (require.main === module) {
  main();
}

module.exports = {
  getRecentCommits,
  getChangedFiles,
  categorizeCommits,
  analyzeChangedFiles,
  generateChangelog,
  saveChangelog,
};
