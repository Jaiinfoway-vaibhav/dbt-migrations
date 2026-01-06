"""Export daily briefings to JSON files."""

import json
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Optional

logger = logging.getLogger(__name__)


class JSONExporter:
    """Exports daily briefings to JSON files with automatic cleanup."""

    def __init__(self, export_base_path: str = "/data/exports/daily"):
        """Initialize JSON exporter.

        Args:
            export_base_path: Base directory for JSON exports
        """
        self.export_base_path = Path(export_base_path)
        # Resolve relative paths from current working directory
        if not self.export_base_path.is_absolute():
            # If relative path, make it relative to project root
            import os
            project_root = Path(os.getcwd())
            self.export_base_path = project_root / self.export_base_path
        try:
            self.export_base_path.mkdir(parents=True, exist_ok=True)
            logger.info(f"Initialized JSON Exporter at {self.export_base_path}")
        except (OSError, PermissionError) as e:
            logger.warning(f"Could not create export directory {self.export_base_path}: {e}")
            logger.warning("JSON export functionality will be disabled")
            # Create a temporary directory in /tmp as fallback
            import tempfile
            self.export_base_path = Path(tempfile.mkdtemp(prefix="daily-briefing-"))
            logger.info(f"Using temporary directory: {self.export_base_path}")

    async def export_daily_briefing(
        self,
        user_id: str,
        briefing_date: str,
        data: Dict
    ) -> str:
        """Export briefing to JSON file.

        File structure: /data/exports/daily/{user_id}/{date}.json

        Args:
            user_id: User identifier
            briefing_date: Briefing date (YYYY-MM-DD)
            data: Briefing data to export

        Returns:
            Path to exported file
        """
        try:
            # Create user directory
            user_dir = self.export_base_path / user_id
            user_dir.mkdir(parents=True, exist_ok=True)

            # Create file path
            file_path = user_dir / f"{briefing_date}.json"

            # Export data with metadata
            export_data = {
                "user_id": user_id,
                "date": briefing_date,
                "exported_at": datetime.utcnow().isoformat(),
                **data
            }

            # Write to file with pretty formatting
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(export_data, f, indent=2, default=str, ensure_ascii=False)

            logger.info(f"✓ Exported briefing to {file_path}")
            return str(file_path)

        except Exception as e:
            logger.error(f"Error exporting briefing for {user_id} on {briefing_date}: {e}")
            raise

    async def cleanup_old_exports(self, retention_days: int = 30) -> int:
        """Delete exports older than retention period.

        Args:
            retention_days: Number of days to keep exports

        Returns:
            Number of files deleted
        """
        try:
            cutoff_date = datetime.now() - timedelta(days=retention_days)
            deleted_count = 0

            for user_dir in self.export_base_path.iterdir():
                if not user_dir.is_dir():
                    continue

                for file_path in user_dir.glob("*.json"):
                    try:
                        # Parse date from filename (YYYY-MM-DD.json)
                        file_date = datetime.strptime(file_path.stem, "%Y-%m-%d")

                        if file_date < cutoff_date:
                            file_path.unlink()
                            deleted_count += 1
                            logger.debug(f"Deleted old export: {file_path}")

                    except (ValueError, OSError) as e:
                        logger.warning(f"Error processing file {file_path}: {e}")
                        continue

                # Remove empty user directories
                try:
                    if not any(user_dir.iterdir()):
                        user_dir.rmdir()
                        logger.debug(f"Removed empty directory: {user_dir}")
                except OSError:
                    pass

            logger.info(f"✓ Cleaned up {deleted_count} old exports (retention: {retention_days} days)")
            return deleted_count

        except Exception as e:
            logger.error(f"Error during cleanup: {e}")
            return 0

    def get_export_path(self, user_id: str, briefing_date: str) -> Optional[Path]:
        """Get path to export file if it exists.

        Args:
            user_id: User identifier
            briefing_date: Briefing date (YYYY-MM-DD)

        Returns:
            Path object if file exists, None otherwise
        """
        file_path = self.export_base_path / user_id / f"{briefing_date}.json"
        return file_path if file_path.exists() else None

    async def load_export(self, user_id: str, briefing_date: str) -> Optional[Dict]:
        """Load exported briefing from file.

        Args:
            user_id: User identifier
            briefing_date: Briefing date (YYYY-MM-DD)

        Returns:
            Briefing data dict or None if not found
        """
        file_path = self.get_export_path(user_id, briefing_date)

        if not file_path:
            return None

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading export from {file_path}: {e}")
            return None
