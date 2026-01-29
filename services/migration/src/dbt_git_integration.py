"""DBT Git Integration - Version control for DBT models.

This module provides Git integration for DBT projects including:
- Auto-commit of model changes
- Pull request creation for approvals
- Version tracking per migration
- Branch management
"""

import logging
import os
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)


class DBTGitIntegration:
    """Manages Git version control for DBT projects."""

    def __init__(
        self,
        project_path: str,
        github_token: Optional[str] = None,
        repo_owner: Optional[str] = None,
        repo_name: Optional[str] = None,
    ):
        """Initialize Git integration.

        Args:
            project_path: Path to the DBT project
            github_token: GitHub personal access token for API calls
            repo_owner: GitHub repository owner (username or org)
            repo_name: GitHub repository name
        """
        self.project_path = Path(project_path)
        self.github_token = github_token or os.getenv("GITHUB_TOKEN")
        self.repo_owner = repo_owner or os.getenv("GITHUB_REPO_OWNER")
        self.repo_name = repo_name or os.getenv("GITHUB_REPO_NAME")
        self.github_api_url = "https://api.github.com"

    def _run_git(self, *args, **kwargs) -> subprocess.CompletedProcess:
        """Run a git command in the project directory."""
        return subprocess.run(
            ["git", *args],
            cwd=str(self.project_path),
            capture_output=True,
            text=True,
            **kwargs,
        )

    def _get_github_headers(self) -> Dict[str, str]:
        """Get headers for GitHub API requests."""
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "DBT-Migration-Tool",
        }
        if self.github_token:
            headers["Authorization"] = f"token {self.github_token}"
        return headers

    def init_repository(self) -> Dict[str, Any]:
        """Initialize a Git repository if not already initialized.

        Returns:
            Result dict with success status
        """
        git_dir = self.project_path / ".git"
        
        if git_dir.exists():
            return {"success": True, "message": "Repository already initialized"}

        result = self._run_git("init")
        
        if result.returncode != 0:
            return {"success": False, "error": result.stderr}

        # Create .gitignore for DBT projects
        gitignore_content = """# DBT artifacts
target/
dbt_packages/
logs/

# Environment
.env
*.env

# IDE
.idea/
.vscode/
*.swp

# Python
__pycache__/
*.pyc
.venv/

# Profiles (may contain secrets)
profiles/profiles.yml
"""
        gitignore_path = self.project_path / ".gitignore"
        gitignore_path.write_text(gitignore_content)

        # Initial commit
        self._run_git("add", ".")
        self._run_git("commit", "-m", "Initial DBT project setup")

        logger.info(f"Initialized Git repository at {self.project_path}")
        
        return {"success": True, "message": "Repository initialized"}

    def get_status(self) -> Dict[str, Any]:
        """Get current Git status.

        Returns:
            Status dict with branch, changes, modified_files, untracked_files, etc.
        """
        # Get current branch
        branch_result = self._run_git("rev-parse", "--abbrev-ref", "HEAD")
        current_branch = branch_result.stdout.strip() if branch_result.returncode == 0 else "unknown"

        # Get status
        status_result = self._run_git("status", "--porcelain")
        
        changes = []
        modified_files = []
        untracked_files = []
        
        if status_result.returncode == 0:
            for line in status_result.stdout.strip().split("\n"):
                if line:
                    status_code = line[:2]
                    file_path = line[3:]
                    changes.append({
                        "status": status_code.strip(),
                        "file": file_path,
                    })
                    
                    # Categorize files
                    if status_code.strip() == "??":
                        untracked_files.append(file_path)
                    elif status_code.strip() in ["M", "MM", "A", "AM", "D"]:
                        modified_files.append(file_path)

        # Get last commit
        log_result = self._run_git("log", "-1", "--format=%H|%s|%ai")
        last_commit = None
        if log_result.returncode == 0 and log_result.stdout.strip():
            parts = log_result.stdout.strip().split("|")
            if len(parts) >= 3:
                last_commit = {
                    "hash": parts[0],
                    "message": parts[1],
                    "date": parts[2],
                }

        return {
            "branch": current_branch,
            "changes": changes,
            "modified_files": modified_files,
            "untracked_files": untracked_files,
            "has_changes": len(changes) > 0,
            "last_commit": last_commit,
        }

    def get_commit_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get Git commit history.

        Args:
            limit: Maximum number of commits to return

        Returns:
            List of commit dicts with sha, message, author, date, files_changed
        """
        commits = []
        
        # Get commit log with format
        log_result = self._run_git(
            "log", 
            f"-{limit}", 
            "--format=%H|%s|%an|%ai",
            "--name-only"
        )
        
        if log_result.returncode != 0:
            return commits
        
        lines = log_result.stdout.strip().split("\n")
        current_commit = None
        
        for line in lines:
            if "|" in line and len(line.split("|")) >= 4:
                # This is a commit line
                if current_commit:
                    commits.append(current_commit)
                
                parts = line.split("|")
                current_commit = {
                    "sha": parts[0],
                    "message": parts[1],
                    "author": parts[2],
                    "date": parts[3],
                    "files_changed": [],
                }
            elif line and current_commit:
                # This is a file name
                current_commit["files_changed"].append(line)
        
        # Add the last commit
        if current_commit:
            commits.append(current_commit)
        
        return commits

    def create_branch(self, branch_name: str, from_branch: str = "main") -> Dict[str, Any]:
        """Create a new branch.

        Args:
            branch_name: Name of the new branch
            from_branch: Branch to create from

        Returns:
            Result dict
        """
        # Check if branch already exists
        branch_check = self._run_git("rev-parse", "--verify", branch_name)
        if branch_check.returncode == 0:
            # Branch exists, just checkout
            result = self._run_git("checkout", branch_name)
            if result.returncode == 0:
                logger.info(f"Checked out existing branch: {branch_name}")
                return {"success": True, "branch": branch_name}
        
        # Get current branch to see if we have any commits
        current_branch = self._run_git("rev-parse", "--abbrev-ref", "HEAD")
        
        # Try to checkout the source branch
        checkout_result = self._run_git("checkout", from_branch)
        if checkout_result.returncode != 0:
            # Try master if main doesn't exist
            checkout_result = self._run_git("checkout", "master")
            if checkout_result.returncode != 0:
                # Neither main nor master exists - we're probably on a fresh repo
                # Just create the branch from current state
                logger.warning(f"Could not checkout {from_branch} or master, creating branch from current state")

        # Create and checkout new branch
        result = self._run_git("checkout", "-b", branch_name)
        
        if result.returncode != 0:
            # Branch might already exist, try just checking out
            if "already exists" in result.stderr:
                checkout_result = self._run_git("checkout", branch_name)
                if checkout_result.returncode == 0:
                    logger.info(f"Checked out existing branch: {branch_name}")
                    return {"success": True, "branch": branch_name}
            return {"success": False, "error": result.stderr}

        logger.info(f"Created branch: {branch_name}")
        
        return {"success": True, "branch": branch_name}

    def commit_changes(
        self,
        message: str,
        files: Optional[List[str]] = None,
        author_name: Optional[str] = None,
        author_email: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Commit changes to the repository.

        Args:
            message: Commit message
            files: Specific files to commit (None = all changes)
            author_name: Optional author name
            author_email: Optional author email

        Returns:
            Result dict with commit hash
        """
        # Stage files
        if files:
            for file in files:
                self._run_git("add", file)
        else:
            self._run_git("add", ".")

        # Check if there are changes to commit
        status = self.get_status()
        if not status["has_changes"]:
            return {"success": False, "error": "No changes to commit"}

        # Build commit command
        cmd = ["commit", "-m", message]
        
        if author_name and author_email:
            cmd.extend(["--author", f"{author_name} <{author_email}>"])

        result = self._run_git(*cmd)
        
        if result.returncode != 0:
            return {"success": False, "error": result.stderr}

        # Get commit hash
        hash_result = self._run_git("rev-parse", "HEAD")
        commit_hash = hash_result.stdout.strip() if hash_result.returncode == 0 else None

        logger.info(f"Committed changes: {commit_hash[:8]} - {message}")
        
        return {
            "success": True,
            "commit_hash": commit_hash,
            "message": message,
        }

    def push_branch(self, branch_name: Optional[str] = None, remote: str = "origin") -> Dict[str, Any]:
        """Push a branch to remote.

        Args:
            branch_name: Branch to push (None = current branch)
            remote: Remote name

        Returns:
            Result dict
        """
        if branch_name is None:
            branch_result = self._run_git("rev-parse", "--abbrev-ref", "HEAD")
            branch_name = branch_result.stdout.strip()

        logger.info(f"Attempting to push branch '{branch_name}' to remote '{remote}'")
        logger.info(f"GitHub config: owner={self.repo_owner}, repo={self.repo_name}, token={'set' if self.github_token else 'NOT SET'}")

        if not self.github_token:
            logger.error("GITHUB_TOKEN is not set - push will likely fail")
            return {"success": False, "error": "GITHUB_TOKEN environment variable is not set"}
        
        if not self.repo_owner or not self.repo_name:
            logger.error("GITHUB_REPO_OWNER or GITHUB_REPO_NAME is not set")
            return {"success": False, "error": "GitHub repository not configured (GITHUB_REPO_OWNER and GITHUB_REPO_NAME required)"}

        # Check if remote exists, if not configure it
        remote_result = self._run_git("remote", "get-url", remote)
        if remote_result.returncode != 0:
            # Configure the remote with token for authentication
            remote_url = f"https://{self.github_token}@github.com/{self.repo_owner}/{self.repo_name}.git"
            logger.info(f"Adding remote {remote} -> https://github.com/{self.repo_owner}/{self.repo_name}.git (with token)")
            add_result = self._run_git("remote", "add", remote, remote_url)
            if add_result.returncode != 0:
                logger.error(f"Could not add remote: {add_result.stderr}")
                return {"success": False, "error": f"Failed to add remote: {add_result.stderr}"}
        else:
            # Update existing remote URL to include token
            current_url = remote_result.stdout.strip()
            logger.info(f"Remote already exists with URL: {current_url[:50]}...")
            if "github.com" in current_url:
                new_url = f"https://{self.github_token}@github.com/{self.repo_owner}/{self.repo_name}.git"
                logger.info(f"Updating remote URL to include token")
                self._run_git("remote", "set-url", remote, new_url)

        # First push attempt
        logger.info(f"Running: git push -u {remote} {branch_name}")
        result = self._run_git("push", "-u", remote, branch_name)
        
        if result.returncode != 0:
            logger.warning(f"Initial push failed: {result.stderr}")
            
            # If push fails, try force pushing to create the branch
            logger.info(f"Retrying with --force")
            result = self._run_git("push", "-u", "--force", remote, branch_name)
            
            if result.returncode != 0:
                logger.error(f"Force push also failed: {result.stderr}")
                return {"success": False, "error": result.stderr}

        logger.info(f"Successfully pushed branch: {branch_name} to {remote}")
        
        return {"success": True, "branch": branch_name, "remote": remote}

    async def create_pull_request(
        self,
        title: str,
        body: str,
        head_branch: str,
        base_branch: str = "main",
        draft: bool = False,
    ) -> Dict[str, Any]:
        """Create a GitHub pull request.

        Args:
            title: PR title
            body: PR description
            head_branch: Branch with changes
            base_branch: Branch to merge into
            draft: Create as draft PR

        Returns:
            Result dict with PR URL
        """
        if not self.github_token:
            return {"success": False, "error": "GitHub token not configured"}

        if not self.repo_owner or not self.repo_name:
            return {"success": False, "error": "GitHub repository not configured"}

        url = f"{self.github_api_url}/repos/{self.repo_owner}/{self.repo_name}/pulls"
        
        payload = {
            "title": title,
            "body": body,
            "head": head_branch,
            "base": base_branch,
            "draft": draft,
        }

        async with httpx.AsyncClient() as client:
            response = await client.post(
                url,
                json=payload,
                headers=self._get_github_headers(),
            )

            if response.status_code == 201:
                data = response.json()
                logger.info(f"Created PR: {data['html_url']}")
                return {
                    "success": True,
                    "pr_number": data["number"],
                    "pr_url": data["html_url"],
                    "title": title,
                }
            else:
                return {
                    "success": False,
                    "error": f"Failed to create PR: {response.status_code} - {response.text}",
                }

    async def get_pull_request_status(self, pr_number: int) -> Dict[str, Any]:
        """Get status of a pull request.

        Args:
            pr_number: PR number

        Returns:
            PR status dict
        """
        if not self.github_token:
            return {"success": False, "error": "GitHub token not configured"}

        url = f"{self.github_api_url}/repos/{self.repo_owner}/{self.repo_name}/pulls/{pr_number}"

        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=self._get_github_headers())

            if response.status_code == 200:
                data = response.json()
                return {
                    "success": True,
                    "pr_number": pr_number,
                    "state": data["state"],
                    "merged": data["merged"],
                    "mergeable": data["mergeable"],
                    "title": data["title"],
                    "user": data["user"]["login"],
                    "created_at": data["created_at"],
                    "updated_at": data["updated_at"],
                    "html_url": data["html_url"],
                }
            else:
                return {"success": False, "error": f"Failed to get PR: {response.status_code}"}

    async def approve_pull_request(
        self,
        pr_number: int,
        comment: str = "Approved by migration system",
    ) -> Dict[str, Any]:
        """Approve a pull request (create review).

        Args:
            pr_number: PR number
            comment: Approval comment

        Returns:
            Result dict
        """
        if not self.github_token:
            return {"success": False, "error": "GitHub token not configured"}

        url = f"{self.github_api_url}/repos/{self.repo_owner}/{self.repo_name}/pulls/{pr_number}/reviews"

        payload = {
            "body": comment,
            "event": "APPROVE",
        }

        async with httpx.AsyncClient() as client:
            response = await client.post(
                url,
                json=payload,
                headers=self._get_github_headers(),
            )

            if response.status_code == 200:
                logger.info(f"Approved PR #{pr_number}")
                return {"success": True, "pr_number": pr_number, "approved": True}
            else:
                return {"success": False, "error": f"Failed to approve PR: {response.status_code}"}

    async def merge_pull_request(
        self,
        pr_number: int,
        merge_method: str = "squash",
        commit_title: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Merge a pull request.

        Args:
            pr_number: PR number
            merge_method: Merge method (merge, squash, rebase)
            commit_title: Optional commit title

        Returns:
            Result dict
        """
        if not self.github_token:
            return {"success": False, "error": "GitHub token not configured"}

        url = f"{self.github_api_url}/repos/{self.repo_owner}/{self.repo_name}/pulls/{pr_number}/merge"

        payload = {"merge_method": merge_method}
        if commit_title:
            payload["commit_title"] = commit_title

        async with httpx.AsyncClient() as client:
            response = await client.put(
                url,
                json=payload,
                headers=self._get_github_headers(),
            )

            if response.status_code == 200:
                data = response.json()
                logger.info(f"Merged PR #{pr_number}")
                return {
                    "success": True,
                    "pr_number": pr_number,
                    "merged": True,
                    "sha": data.get("sha"),
                }
            else:
                return {"success": False, "error": f"Failed to merge PR: {response.status_code} - {response.text}"}

    def get_diff(self, commit1: str = "HEAD~1", commit2: str = "HEAD") -> Dict[str, Any]:
        """Get diff between commits.

        Args:
            commit1: First commit reference
            commit2: Second commit reference

        Returns:
            Diff result
        """
        result = self._run_git("diff", commit1, commit2)
        
        if result.returncode != 0:
            return {"success": False, "error": result.stderr}

        return {
            "success": True,
            "diff": result.stdout,
            "commit1": commit1,
            "commit2": commit2,
        }

    def get_file_history(self, file_path: str, limit: int = 10) -> Dict[str, Any]:
        """Get commit history for a file.

        Args:
            file_path: Path to the file
            limit: Maximum number of commits

        Returns:
            History dict
        """
        result = self._run_git(
            "log",
            f"-{limit}",
            "--format=%H|%s|%an|%ai",
            "--",
            file_path,
        )

        if result.returncode != 0:
            return {"success": False, "error": result.stderr}

        commits = []
        for line in result.stdout.strip().split("\n"):
            if line:
                parts = line.split("|")
                if len(parts) >= 4:
                    commits.append({
                        "hash": parts[0],
                        "message": parts[1],
                        "author": parts[2],
                        "date": parts[3],
                    })

        return {
            "success": True,
            "file": file_path,
            "commits": commits,
        }

    def tag_version(
        self,
        tag_name: str,
        message: Optional[str] = None,
        push: bool = False,
    ) -> Dict[str, Any]:
        """Create a version tag.

        Args:
            tag_name: Tag name (e.g., v1.0.0)
            message: Tag message
            push: Push tag to remote

        Returns:
            Result dict
        """
        if message:
            result = self._run_git("tag", "-a", tag_name, "-m", message)
        else:
            result = self._run_git("tag", tag_name)

        if result.returncode != 0:
            return {"success": False, "error": result.stderr}

        if push:
            push_result = self._run_git("push", "origin", tag_name)
            if push_result.returncode != 0:
                return {"success": False, "error": f"Tag created but push failed: {push_result.stderr}"}

        logger.info(f"Created tag: {tag_name}")
        
        return {"success": True, "tag": tag_name, "pushed": push}


class DBTModelVersionControl:
    """High-level version control for DBT models with approval workflows."""

    def __init__(self, project_path: str, migration_id: str, **kwargs):
        """Initialize model version control.

        Args:
            project_path: Path to DBT project
            migration_id: Migration ID for tracking
            **kwargs: Additional args for DBTGitIntegration
        """
        self.git = DBTGitIntegration(project_path, **kwargs)
        self.migration_id = migration_id
        self.project_path = Path(project_path)

    def setup_migration_branch(self) -> Dict[str, Any]:
        """Set up a branch for this migration.

        Returns:
            Branch setup result
        """
        branch_name = f"migration/{self.migration_id}"
        
        # Initialize repo if needed
        self.git.init_repository()
        
        # Create migration branch
        result = self.git.create_branch(branch_name)
        
        return result

    def commit_model_change(
        self,
        model_name: str,
        change_type: str,
        description: str,
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Commit a model change with standardized message.

        Args:
            model_name: Name of the model
            change_type: Type of change (create, update, delete)
            description: Change description
            user_id: User who made the change

        Returns:
            Commit result
        """
        timestamp = datetime.utcnow().isoformat()
        
        message = f"""[{change_type.upper()}] {model_name}

{description}

Migration: {self.migration_id}
Timestamp: {timestamp}
"""
        if user_id:
            message += f"User: {user_id}\n"

        return self.git.commit_changes(message)

    async def request_approval(
        self,
        title: Optional[str] = None,
        description: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a PR for approval of migration changes.

        Args:
            title: PR title
            description: PR description

        Returns:
            PR creation result
        """
        branch_name = f"migration/{self.migration_id}"
        
        # Push branch first
        push_result = self.git.push_branch(branch_name)
        if not push_result.get("success"):
            return push_result

        # Create PR
        pr_title = title or f"Migration: {self.migration_id}"
        pr_body = description or f"""## Migration PR

This PR contains DBT model changes for migration `{self.migration_id}`.

### Changes
- DBT models for data transformation
- Schema definitions
- Tests and validations

### Checklist
- [ ] Models reviewed
- [ ] Tests pass
- [ ] Documentation updated
"""

        return await self.git.create_pull_request(
            title=pr_title,
            body=pr_body,
            head_branch=branch_name,
        )

    def finalize_migration(self, version: str) -> Dict[str, Any]:
        """Tag and finalize a migration after approval.

        Args:
            version: Version tag for this migration

        Returns:
            Finalization result
        """
        tag_name = f"migration-{self.migration_id}-{version}"
        message = f"Migration {self.migration_id} completed - version {version}"
        
        return self.git.tag_version(tag_name, message, push=True)
