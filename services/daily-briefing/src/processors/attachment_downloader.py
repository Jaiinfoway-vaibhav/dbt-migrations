"""Download attachments from emails and Slack messages."""

import logging
import httpx
from pathlib import Path
from typing import Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class AttachmentDownloader:
    """Downloads attachments from various sources via MCP Gateway."""

    def __init__(self, mcp_gateway_url: str, storage_path: str):
        """Initialize attachment downloader.

        Args:
            mcp_gateway_url: URL of MCP Gateway service
            storage_path: Base path for storing attachments (e.g., "/data/attachments")
        """
        self.mcp_gateway_url = mcp_gateway_url
        self.storage_path = Path(storage_path)
        # Resolve relative paths from current working directory
        if not self.storage_path.is_absolute():
            import os
            project_root = Path(os.getcwd())
            self.storage_path = project_root / self.storage_path
        try:
            self.storage_path.mkdir(parents=True, exist_ok=True)
        except (OSError, PermissionError) as e:
            logger.warning(f"Could not create attachment storage directory {self.storage_path}: {e}")
            # Create a temporary directory in /tmp as fallback
            import tempfile
            self.storage_path = Path(tempfile.mkdtemp(prefix="daily-briefing-attachments-"))
            logger.info(f"Using temporary directory: {self.storage_path}")

    async def download_email_attachment(
        self,
        source: str,
        user_id: str,
        message_id: str,
        attachment_id: str,
        filename: str
    ) -> Optional[dict]:
        """Download email attachment via MCP Gateway.

        Args:
            source: Source service ('gmail' or 'zoho')
            user_id: User identifier
            message_id: Email message ID
            attachment_id: Attachment ID within the email
            filename: Attachment filename

        Returns:
            Dict with file_path, size, mime_type, or None if failed
        """
        try:
            # Determine MCP tool name based on source
            tool_name = f"{source}.get_attachment" if source in ["gmail", "zoho"] else None

            if not tool_name:
                logger.error(f"Unsupported email source: {source}")
                return None

            # Call MCP Gateway to get attachment
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    f"{self.mcp_gateway_url}/api/tools/execute",
                    json={
                        "tool": tool_name,
                        "arguments": {
                            "message_id": message_id,
                            "attachment_id": attachment_id
                        }
                    }
                )

                if response.status_code != 200:
                    logger.error(f"Failed to download attachment from {source}: {response.text}")
                    return None

                attachment_data = response.json()

                # Create user directory with today's date
                today = datetime.now().strftime("%Y-%m-%d")
                user_dir = self.storage_path / user_id / today
                user_dir.mkdir(parents=True, exist_ok=True)

                # Save attachment to disk
                file_path = user_dir / filename

                # Handle both base64 and binary data
                content = attachment_data.get("content")
                if attachment_data.get("encoding") == "base64":
                    import base64
                    content = base64.b64decode(content)

                with open(file_path, "wb") as f:
                    f.write(content if isinstance(content, bytes) else content.encode())

                logger.info(f"✓ Downloaded {filename} from {source} to {file_path}")

                return {
                    "file_path": str(file_path),
                    "size": file_path.stat().st_size,
                    "mime_type": attachment_data.get("mime_type", "application/octet-stream")
                }

        except Exception as e:
            logger.error(f"Error downloading email attachment {filename}: {e}")
            return None

    async def download_slack_file(
        self,
        user_id: str,
        file_id: str,
        filename: str,
        download_url: Optional[str] = None
    ) -> Optional[dict]:
        """Download Slack file via MCP Gateway.

        Args:
            user_id: User identifier
            file_id: Slack file ID
            filename: File name
            download_url: Optional direct download URL

        Returns:
            Dict with file_path, size, mime_type, or None if failed
        """
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                # If download URL provided, use it directly
                if download_url:
                    response = await client.get(download_url)
                else:
                    # Otherwise, call MCP Gateway
                    response = await client.post(
                        f"{self.mcp_gateway_url}/api/tools/execute",
                        json={
                            "tool": "slack.download_file",
                            "arguments": {
                                "file_id": file_id
                            }
                        }
                    )

                if response.status_code != 200:
                    logger.error(f"Failed to download Slack file {filename}: {response.text}")
                    return None

                # Create user directory with today's date
                today = datetime.now().strftime("%Y-%m-%d")
                user_dir = self.storage_path / user_id / today
                user_dir.mkdir(parents=True, exist_ok=True)

                # Save file to disk
                file_path = user_dir / filename

                with open(file_path, "wb") as f:
                    f.write(response.content)

                logger.info(f"✓ Downloaded Slack file {filename} to {file_path}")

                return {
                    "file_path": str(file_path),
                    "size": file_path.stat().st_size,
                    "mime_type": response.headers.get("Content-Type", "application/octet-stream")
                }

        except Exception as e:
            logger.error(f"Error downloading Slack file {filename}: {e}")
            return None

    async def process_activity_attachments(
        self,
        activity: dict
    ) -> list[dict]:
        """Download all attachments from an activity.

        Args:
            activity: Activity dict with metadata containing attachments

        Returns:
            List of downloaded file info dicts
        """
        downloaded_files = []

        try:
            activity_type = activity.get("activity_type")
            metadata = activity.get("metadata", {})
            user_id = activity.get("user_id")

            if not metadata.get("has_attachments"):
                return downloaded_files

            attachments = metadata.get("attachments", [])

            # Process email attachments
            if activity_type == "email":
                source = activity.get("source")  # 'gmail' or 'zoho'
                message_id = metadata.get("message_id")

                for attachment in attachments:
                    file_info = await self.download_email_attachment(
                        source=source,
                        user_id=user_id,
                        message_id=message_id,
                        attachment_id=attachment.get("id") or attachment.get("attachment_id"),
                        filename=attachment["filename"]
                    )

                    if file_info:
                        downloaded_files.append(file_info)

            # Process Slack file uploads
            elif activity_type == "message":
                for file_info_slack in metadata.get("files", []):
                    file_info = await self.download_slack_file(
                        user_id=user_id,
                        file_id=file_info_slack.get("id"),
                        filename=file_info_slack.get("filename"),
                        download_url=file_info_slack.get("url")
                    )

                    if file_info:
                        downloaded_files.append(file_info)

            logger.info(f"Downloaded {len(downloaded_files)} attachments from activity {activity.get('id')}")

        except Exception as e:
            logger.error(f"Error processing activity attachments: {e}")

        return downloaded_files
