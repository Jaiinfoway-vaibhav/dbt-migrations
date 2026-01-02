/**
 * Jest configuration for Next.js UI testing
 */

// eslint-disable-next-line @typescript-eslint/no-require-imports
const nextJest = require('next/jest');

const createJestConfig = nextJest({
  // Provide the path to your Next.js app
  dir: './',
});

/** @type {import('jest').Config} */
const customJestConfig = {
  setupFilesAfterEnv: ['<rootDir>/jest.setup.js'],
  testEnvironment: 'jsdom',
  moduleNameMapper: {
    // Handle module aliases (if you use them in your Next.js app)
    '^@/(.*)$': '<rootDir>/$1',
    '^@components/(.*)$': '<rootDir>/app/components/$1',
    '^@lib/(.*)$': '<rootDir>/app/lib/$1',
    '^@hooks/(.*)$': '<rootDir>/app/hooks/$1',
  },
  testPathIgnorePatterns: [
    '<rootDir>/node_modules/',
    '<rootDir>/.next/',
    '<rootDir>/e2e/',
  ],
  transformIgnorePatterns: [
    'node_modules/(?!(react-markdown|remark-gfm|rehype-highlight|unified|bail|devlop|is-plain-obj|trough|vfile|vfile-message|unist-util-stringify-position|mdast-util-from-markdown|micromark|decode-named-character-reference|character-entities|mdast-util-to-string|unist-util-position|unist-util-visit|unist-util-is|hast-util-to-html|hastscript|property-information|space-separated-tokens|comma-separated-tokens|hast-util-parse-selector|web-namespaces|hast-util-whitespace|zwitch|longest-streak|escape-string-regexp|markdown-table|ccount|mdast-util-to-hast|mdast-util-definitions|unist-builder|hast-util-raw|hast|property-information|space-separated-tokens|comma-separated-tokens|hast-util-parse-selector|web-namespaces|hast-util-whitespace|zwitch|longest-streak|escape-string-regexp|markdown-table|ccount|mdast-util-to-hast|mdast-util-definitions|unist-builder|hast-util-raw|hast)/)',
  ],
  collectCoverageFrom: [
    'app/**/*.{js,jsx,ts,tsx}',
    '!app/**/*.d.ts',
    '!app/**/layout.tsx',
    '!app/**/loading.tsx',
    '!app/**/error.tsx',
    '!app/**/not-found.tsx',
  ],
  coverageThreshold: {
    global: {
      branches: 50,
      functions: 50,
      lines: 50,
      statements: 50,
    },
  },
  testMatch: [
    '**/__tests__/**/*.[jt]s?(x)',
    '**/?(*.)+(spec|test).[jt]s?(x)',
  ],
};

module.exports = createJestConfig(customJestConfig);
