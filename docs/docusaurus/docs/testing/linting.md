---
sidebar_position: 2
---

# Linting & Code Quality

Guide to running linters and maintaining code quality in Intellibooks Studio.

## Overview

The project uses multiple linting and formatting tools:

| Tool | Language | Purpose |
|------|----------|---------|
| ESLint | TypeScript/JavaScript | Code quality and style |
| Prettier | All | Code formatting |
| Ruff | Python | Linting and formatting |
| mypy | Python | Type checking |
| Bandit | Python | Security scanning |

## Quick Commands

```bash
# Run all linters
pnpm lint

# Fix auto-fixable issues
pnpm lint:fix

# Format all code
pnpm format

# Check formatting
pnpm format:check
```

## TypeScript/JavaScript Linting

### ESLint

Configuration: `.eslintrc.js` or `eslint.config.js`

```bash
# Lint TypeScript files
pnpm eslint "apps/ui/**/*.{ts,tsx}"

# Lint with auto-fix
pnpm eslint "apps/ui/**/*.{ts,tsx}" --fix

# Lint specific directory
pnpm eslint "mcp-servers/github-mcp/src/**/*.ts"
```

### ESLint Rules

Key rules enforced:
- `@typescript-eslint/no-unused-vars` - No unused variables
- `@typescript-eslint/explicit-function-return-type` - Explicit return types
- `react-hooks/rules-of-hooks` - React hooks rules
- `react-hooks/exhaustive-deps` - Dependency arrays

### Prettier

Configuration: `.prettierrc`

```json
{
  "semi": true,
  "trailingComma": "es5",
  "singleQuote": false,
  "printWidth": 100,
  "tabWidth": 2
}
```

```bash
# Format all files
pnpm prettier --write .

# Check formatting
pnpm prettier --check .

# Format specific directory
pnpm prettier --write "apps/ui/**/*.{ts,tsx,css}"
```

## Python Linting

### Ruff

Configuration: `pyproject.toml`

```toml
[tool.ruff]
line-length = 100
target-version = "py312"

[tool.ruff.lint]
select = ["E", "F", "I", "N", "W", "B", "C4", "UP"]
ignore = ["E501"]
```

```bash
# Lint Python files
ruff check services/rag/

# Fix auto-fixable issues
ruff check services/rag/ --fix

# Format Python files
ruff format services/rag/
```

### mypy (Type Checking)

Configuration: `pyproject.toml`

```toml
[tool.mypy]
python_version = "3.12"
strict = true
ignore_missing_imports = true
```

```bash
# Type check Python files
mypy services/rag/src/

# Type check all services
mypy services/
```

### Bandit (Security)

```bash
# Security scan
bandit -r services/rag/src/ -ll

# Scan all Python code
bandit -r services/ packages/ -ll --exclude tests
```

## Pre-commit Hooks

Install pre-commit hooks to run linters automatically:

```bash
# Install pre-commit
pip install pre-commit

# Install hooks
pre-commit install

# Run manually
pre-commit run --all-files
```

Configuration: `.pre-commit-config.yaml`

```yaml
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v4.5.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-json

  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.1.8
    hooks:
      - id: ruff
        args: [--fix]
      - id: ruff-format

  - repo: https://github.com/pre-commit/mirrors-eslint
    rev: v8.56.0
    hooks:
      - id: eslint
        files: \.[jt]sx?$
        types: [file]
        additional_dependencies:
          - eslint
          - typescript
          - "@typescript-eslint/parser"
          - "@typescript-eslint/eslint-plugin"
```

## CI Integration

Linting runs automatically in GitHub Actions:

```yaml
# .github/workflows/ci.yml
lint:
  runs-on: ubuntu-latest
  steps:
    - uses: actions/checkout@v4

    - name: Setup Node.js
      uses: actions/setup-node@v4
      with:
        node-version: '20'

    - name: Install dependencies
      run: pnpm install

    - name: Run ESLint
      run: pnpm lint

    - name: Check formatting
      run: pnpm format:check

    - name: Setup Python
      uses: actions/setup-python@v5
      with:
        python-version: '3.12'

    - name: Run Ruff
      run: |
        pip install ruff
        ruff check services/ packages/

    - name: Run Bandit
      run: |
        pip install bandit
        bandit -r services/ packages/ -ll
```

## IDE Integration

### VS Code

Install extensions:
- ESLint
- Prettier
- Ruff
- Pylance (mypy)

Settings (`.vscode/settings.json`):

```json
{
  "editor.formatOnSave": true,
  "editor.defaultFormatter": "esbenp.prettier-vscode",
  "[python]": {
    "editor.defaultFormatter": "charliermarsh.ruff"
  },
  "eslint.validate": ["javascript", "typescript", "typescriptreact"],
  "python.analysis.typeCheckingMode": "basic"
}
```

## Troubleshooting

### ESLint not finding config

```bash
# Ensure ESLint is installed
pnpm add -D eslint

# Check config is valid
pnpm eslint --print-config src/index.ts
```

### Prettier/ESLint conflicts

Use `eslint-config-prettier` to disable conflicting rules:

```bash
pnpm add -D eslint-config-prettier
```

### Ruff vs Black

Ruff includes a formatter that replaces Black. Use `ruff format` instead of `black`.

### mypy import errors

Add stubs or ignore missing imports:

```toml
[tool.mypy]
ignore_missing_imports = true
```

Or install type stubs:

```bash
pip install types-redis types-requests
```
