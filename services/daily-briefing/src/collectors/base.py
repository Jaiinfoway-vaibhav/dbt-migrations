"""Base collector class for all data sources."""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Dict, List, Optional
import httpx
import logging

logger = logging.getLogger(__name__)


class BaseCollector(ABC):
    """Base class for all data collectors."""

    def __init__(self, nango_secret_key: str, nango_api_url: str = "https://api.nango.dev"):
        """Initialize collector.

        Args:
            nango_secret_key: Nango API secret key
            nango_api_url: Nango API base URL
        """
        self.nango_secret_key = nango_secret_key
        self.nango_api_url = nango_api_url
        self.client: Optional[httpx.AsyncClient] = None

    async def __aenter__(self):
        """Context manager entry."""
        self.client = httpx.AsyncClient(timeout=30.0)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        if self.client:
            await self.client.aclose()

    async def get_nango_connection(self, user_id: str, provider: str) -> Optional[str]:
        """Get Nango connection ID for a provider.

        Args:
            user_id: User ID
            provider: Provider config key (gmail, slack, etc.)

        Returns:
            Connection ID if found, None otherwise
        """
        if not self.client:
            raise RuntimeError("Collector must be used as context manager")

        try:
            response = await self.client.get(
                f"{self.nango_api_url}/connection/{user_id}",
                headers={"Authorization": f"Bearer {self.nango_secret_key}"},
                params={"provider_config_key": provider},
            )

            if response.status_code == 200:
                data = response.json()
                return data.get("connection_id")

            logger.warning(f"No Nango connection found for {provider}: {response.status_code}")
            return None

        except Exception as e:
            logger.error(f"Error getting Nango connection for {provider}: {e}")
            return None

    @abstractmethod
    async def collect(
        self, user_id: str, since: datetime, until: Optional[datetime] = None
    ) -> List[Dict]:
        """Collect data for the given time period.

        Args:
            user_id: User ID
            since: Start datetime
            until: End datetime (default: now)

        Returns:
            List of raw data items
        """
        pass

    @abstractmethod
    def normalize(self, raw_data: Dict) -> Dict:
        """Normalize raw data to standard activity format.

        Args:
            raw_data: Raw data from source

        Returns:
            Normalized activity dict
        """
        pass

    async def collect_and_normalize(
        self, user_id: str, since: datetime, until: Optional[datetime] = None
    ) -> List[Dict]:
        """Collect and normalize data.

        Args:
            user_id: User ID
            since: Start datetime
            until: End datetime

        Returns:
            List of normalized activities
        """
        raw_items = await self.collect(user_id, since, until)

        normalized = []
        for item in raw_items:
            try:
                normalized_item = self.normalize(item)
                normalized.append(normalized_item)
            except Exception as e:
                logger.error(f"Error normalizing item: {e}")
                continue

        return normalized
