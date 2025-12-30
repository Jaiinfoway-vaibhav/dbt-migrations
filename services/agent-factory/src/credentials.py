"""Credential management for agents (encryption, storage, retrieval)."""

import json
import logging
import os
from typing import Any, Dict, List, Optional
from dotenv import load_dotenv
load_dotenv()
from cryptography.fernet import Fernet

from .database import execute_sql, fetch_all, fetch_one

logger = logging.getLogger(__name__)


class CredentialManager:
    """Manages agent credentials securely with encryption."""

    def __init__(self):
        # Get encryption key from environment or generate one
        key = os.getenv("AGENT_CREDENTIALS_ENCRYPTION_KEY")
        if not key:
            # In production, this should be set via environment variable
            # For development, we'll generate a key (not secure for production!)
            # Only log once at debug level to avoid noise
            logger.debug("AGENT_CREDENTIALS_ENCRYPTION_KEY not set - generating temporary key for development")
            key = Fernet.generate_key().decode()
        else:
            # Ensure key is bytes
            if isinstance(key, str):
                key = key.encode()

        try:
            self.cipher = Fernet(key)
        except Exception as e:
            logger.error(f"Failed to initialize encryption: {e}")
            raise

    def _encrypt(self, value: str) -> str:
        """Encrypt a credential value."""
        return self.cipher.encrypt(value.encode()).decode()

    def _decrypt(self, encrypted_value: str) -> str:
        """Decrypt a credential value."""
        return self.cipher.decrypt(encrypted_value.encode()).decode()

    async def store_credentials(
        self,
        agent_id: str,
        user_id: str,
        credentials: Dict[str, Any],
    ) -> None:
        """
        Stores credentials encrypted in database.

        Structure:
        {
            "smtp": {
                "smtp_host": "smtp.gmail.com",
                "smtp_port": "587",
                "smtp_username": "user@example.com",
                "smtp_password": "password"
            },
            "api_key": {
                "openai_api_key": "sk-..."
            }
        }
        """
        for cred_type, cred_dict in credentials.items():
            if not isinstance(cred_dict, dict):
                continue

            for cred_name, cred_value in cred_dict.items():
                if not cred_value:
                    continue

                # Encrypt the value
                encrypted_value = self._encrypt(str(cred_value))

                # Store in database
                await execute_sql(
                    """
                    INSERT INTO agent_credentials 
                    (agent_id, user_id, credential_type, credential_name, credential_value_encrypted)
                    VALUES ($1, $2, $3, $4, $5)
                    ON CONFLICT (agent_id, user_id, credential_type, credential_name)
                    DO UPDATE SET credential_value_encrypted = $5, updated_at = CURRENT_TIMESTAMP
                    """,
                    agent_id,
                    user_id,
                    cred_type,
                    cred_name,
                    encrypted_value,
                )

        logger.info(f"Stored credentials for agent {agent_id}, user {user_id}")

    async def get_credentials(
        self,
        agent_id: str,
        user_id: str,
        credential_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Retrieves and decrypts credentials for agent.

        Returns decrypted credentials ready for use.
        """
        if credential_type:
            query = """
                SELECT credential_type, credential_name, credential_value_encrypted
                FROM agent_credentials
                WHERE agent_id = $1 AND user_id = $2 AND credential_type = $3
            """
            rows = await fetch_all(query, agent_id, user_id, credential_type)
        else:
            query = """
                SELECT credential_type, credential_name, credential_value_encrypted
                FROM agent_credentials
                WHERE agent_id = $1 AND user_id = $2
            """
            rows = await fetch_all(query, agent_id, user_id)

        # Decrypt and organize by type
        result = {}
        for row in rows:
            cred_type = row["credential_type"]
            cred_name = row["credential_name"]
            encrypted_value = row["credential_value_encrypted"]

            try:
                decrypted_value = self._decrypt(encrypted_value)
            except Exception as e:
                logger.error(f"Failed to decrypt credential {cred_type}.{cred_name}: {e}")
                continue

            if cred_type not in result:
                result[cred_type] = {}
            result[cred_type][cred_name] = decrypted_value

        return result

    async def decrypt_credentials(self, encrypted_rows: List[Dict]) -> Dict[str, Any]:
        """Decrypt a list of encrypted credential rows."""
        result = {}
        for row in encrypted_rows:
            cred_type = row["credential_type"]
            cred_name = row["credential_name"]
            encrypted_value = row["credential_value_encrypted"]

            try:
                decrypted_value = self._decrypt(encrypted_value)
            except Exception as e:
                logger.error(f"Failed to decrypt credential {cred_type}.{cred_name}: {e}")
                continue

            if cred_type not in result:
                result[cred_type] = {}
            result[cred_type][cred_name] = decrypted_value

        return result

    async def check_oauth_connection(
        self,
        user_id: str,
        provider: str,  # "gmail", "github", etc.
    ) -> bool:
        """
        Checks if user has OAuth connection via Nango.

        This would need to integrate with Nango API or your OAuth service.
        For now, returns False as placeholder.
        """
        # TODO: Integrate with Nango API to check connections
        # For now, return False
        return False

