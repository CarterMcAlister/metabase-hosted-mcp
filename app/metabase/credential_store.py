"""Encrypted credential storage for Metabase API keys."""

import hashlib
from datetime import datetime

from cryptography.fernet import Fernet
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.credential import MetabaseCredential

settings = get_settings()


class CredentialStore:
    """Manages encrypted storage of Metabase API keys.

    Uses Fernet symmetric encryption (AES-128-CBC with HMAC) for at-rest encryption.
    API keys contain authentication data and must be protected.
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self._fernet = Fernet(settings.encryption_key.encode())

    def _hash_api_key(self, api_key: str) -> str:
        """Hash API key for lookup (not storage)."""
        return hashlib.sha256(api_key.encode()).hexdigest()

    def encrypt(self, api_key: str) -> bytes:
        """Encrypt an API key for storage."""
        return self._fernet.encrypt(api_key.encode())

    def decrypt(self, encrypted_data: bytes) -> str:
        """Decrypt a stored API key."""
        return self._fernet.decrypt(encrypted_data).decode()

    async def get_credential(self, claude_user_id: str) -> MetabaseCredential | None:
        """Get an active credential for a user.

        Returns None if no active credential exists.
        """
        result = await self.db.execute(
            select(MetabaseCredential).where(
                MetabaseCredential.claude_user_id == claude_user_id,
                MetabaseCredential.is_active == True,
            )
        )
        return result.scalar_one_or_none()

    async def get_api_key(self, claude_user_id: str) -> str | None:
        """Get the decrypted API key for a user.

        Returns None if no active credential exists.
        """
        credential = await self.get_credential(claude_user_id)
        if credential:
            return self.decrypt(credential.api_key_encrypted)
        return None

    async def save_credential(
        self,
        claude_user_id: str,
        api_key: str,
        display_name: str | None = None,
    ) -> MetabaseCredential:
        """Save or update a credential for a user.

        If a credential already exists for the user, it will be replaced.
        """
        encrypted = self.encrypt(api_key)
        api_key_hash = self._hash_api_key(api_key)

        # Check for existing credential
        existing = await self.get_credential(claude_user_id)
        if existing:
            # Update existing credential
            existing.api_key_encrypted = encrypted
            existing.api_key_hash = api_key_hash
            existing.display_name = display_name
            await self.db.commit()
            return existing
        else:
            # Create new credential
            credential = MetabaseCredential(
                claude_user_id=claude_user_id,
                api_key_hash=api_key_hash,
                api_key_encrypted=encrypted,
                display_name=display_name,
            )
            self.db.add(credential)
            await self.db.commit()
            return credential

    async def delete_credential(self, claude_user_id: str) -> bool:
        """Soft-delete a credential by marking it inactive.

        Returns True if a credential was deactivated, False if not found.
        """
        result = await self.db.execute(
            update(MetabaseCredential)
            .where(
                MetabaseCredential.claude_user_id == claude_user_id,
                MetabaseCredential.is_active == True,
            )
            .values(is_active=False)
        )
        await self.db.commit()
        return result.rowcount > 0

    async def update_last_used(self, claude_user_id: str) -> None:
        """Update the last_used_at timestamp for a credential."""
        await self.db.execute(
            update(MetabaseCredential)
            .where(MetabaseCredential.claude_user_id == claude_user_id)
            .values(last_used_at=datetime.utcnow())
        )
        await self.db.commit()
