"""Metabase credential model for encrypted API key storage."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class MetabaseCredential(Base):
    """Encrypted Metabase API key storage.

    Each Claude user can have at most one Metabase API key connected.
    API keys persist until explicitly revoked by the user.
    """

    __tablename__ = "metabase_credentials"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    claude_user_id: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    api_key_hash: Mapped[str] = mapped_column(String(64))  # SHA-256 hash for lookup
    api_key_encrypted: Mapped[bytes] = mapped_column(LargeBinary)  # Fernet-encrypted API key
    display_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    last_used_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
