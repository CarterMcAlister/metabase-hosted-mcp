"""Multi-tenant Metabase client pool manager."""

import asyncio
import logging
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.metabase.client import MetabaseClient
from app.metabase.credential_store import CredentialStore

settings = get_settings()
logger = logging.getLogger(__name__)


class NoCredentialError(Exception):
    """Raised when no API key exists for a user."""

    pass


class InvalidCredentialError(Exception):
    """Raised when stored API key is invalid."""

    pass


class ClientPool:
    """Manages MetabaseClient instances for multiple users.

    Key differences from TelegramClient pool:
    - All clients connect to the SAME Metabase instance (shared URL)
    - Each client has different API key (per-user credentials)
    - HTTP clients are stateless, so caching is less critical
    - Still provides LRU eviction and idle cleanup for resource management

    Features:
    - Per-user client caching with LRU eviction
    - Automatic idle client cleanup
    - Thread-safe client access via per-user locks
    - Graceful shutdown of all clients
    """

    def __init__(self, max_clients: int = 100, max_idle_seconds: int = 300):
        """Initialize the client pool.

        Args:
            max_clients: Maximum number of concurrent clients to keep in memory
            max_idle_seconds: Disconnect clients idle longer than this
        """
        self._clients: dict[str, MetabaseClient] = {}
        self._last_used: dict[str, datetime] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._global_lock = asyncio.Lock()
        self._max_clients = max_clients
        self._max_idle_seconds = max_idle_seconds
        self._cleanup_task: asyncio.Task | None = None

    async def start(self) -> None:
        """Start the client pool background tasks."""
        self._cleanup_task = asyncio.create_task(self._cleanup_loop())
        logger.info("Metabase client pool started")

    async def stop(self) -> None:
        """Stop the client pool and disconnect all clients."""
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass

        # Disconnect all clients
        for user_id, client in list(self._clients.items()):
            try:
                await client.disconnect()
            except Exception as e:
                logger.warning(f"Error disconnecting client for {user_id}: {e}")

        self._clients.clear()
        self._last_used.clear()
        logger.info("Metabase client pool stopped")

    async def get_client(
        self,
        claude_user_id: str,
        db: AsyncSession,
    ) -> MetabaseClient:
        """Get or create a connected Metabase client for a user.

        Args:
            claude_user_id: The user's ID from OAuth
            db: Database session for loading stored credentials

        Returns:
            Connected MetabaseClient instance

        Raises:
            NoCredentialError: If no stored API key exists for the user
            InvalidCredentialError: If the stored API key is invalid
        """
        # Get or create lock for this user
        async with self._global_lock:
            if claude_user_id not in self._locks:
                self._locks[claude_user_id] = asyncio.Lock()
            lock = self._locks[claude_user_id]

        async with lock:
            # Check if we have a cached client
            if claude_user_id in self._clients:
                client = self._clients[claude_user_id]
                if client.is_connected:
                    self._last_used[claude_user_id] = datetime.utcnow()
                    return client
                else:
                    # Client disconnected, remove from cache
                    del self._clients[claude_user_id]
                    if claude_user_id in self._last_used:
                        del self._last_used[claude_user_id]

            # Need to create new client - first check capacity
            async with self._global_lock:
                if len(self._clients) >= self._max_clients:
                    await self._evict_oldest()

            # Load API key from database
            credential_store = CredentialStore(db)
            api_key = await credential_store.get_api_key(claude_user_id)

            if not api_key:
                raise NoCredentialError(f"No Metabase API key found for user {claude_user_id}")

            # Create client (shared Metabase URL, user-specific API key)
            client = MetabaseClient(
                base_url=settings.metabase_url,
                api_key=api_key,
            )

            try:
                await client.connect()
                # Verify the API key is still valid
                await client.get_current_user()
            except Exception as e:
                await client.disconnect()
                raise InvalidCredentialError(f"Invalid API key for user {claude_user_id}: {e}")

            # Cache the client
            self._clients[claude_user_id] = client
            self._last_used[claude_user_id] = datetime.utcnow()

            # Update last_used in database
            await credential_store.update_last_used(claude_user_id)

            logger.info(f"Created new Metabase client for user {claude_user_id}")
            return client

    async def revoke_credential(
        self,
        claude_user_id: str,
        db: AsyncSession,
    ) -> None:
        """Revoke a user's API key and disconnect their client.

        Args:
            claude_user_id: The user's ID
            db: Database session
        """
        async with self._global_lock:
            if claude_user_id in self._locks:
                lock = self._locks[claude_user_id]
            else:
                lock = asyncio.Lock()

        async with lock:
            # Disconnect and remove cached client
            if claude_user_id in self._clients:
                client = self._clients.pop(claude_user_id)
                await client.disconnect()

                if claude_user_id in self._last_used:
                    del self._last_used[claude_user_id]

            # Delete credential from database
            credential_store = CredentialStore(db)
            await credential_store.delete_credential(claude_user_id)

        logger.info(f"Revoked credential for user {claude_user_id}")

    async def _evict_oldest(self) -> None:
        """Evict the least recently used client to make room."""
        if not self._last_used:
            return

        # Find oldest
        oldest_user = min(self._last_used.keys(), key=lambda k: self._last_used[k])

        if oldest_user in self._clients:
            client = self._clients.pop(oldest_user)
            try:
                await client.disconnect()
            except Exception as e:
                logger.warning(f"Error disconnecting evicted client: {e}")
            del self._last_used[oldest_user]
            logger.debug(f"Evicted client for user {oldest_user}")

    async def _cleanup_loop(self) -> None:
        """Background task to clean up idle clients."""
        while True:
            try:
                await asyncio.sleep(60)  # Check every minute
                await self._cleanup_idle()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in cleanup loop: {e}")

    async def _cleanup_idle(self) -> None:
        """Disconnect clients that have been idle too long."""
        now = datetime.utcnow()
        to_evict = []

        for user_id, last_used in list(self._last_used.items()):
            idle_seconds = (now - last_used).total_seconds()
            if idle_seconds > self._max_idle_seconds:
                to_evict.append(user_id)

        for user_id in to_evict:
            async with self._global_lock:
                if user_id in self._clients:
                    client = self._clients.pop(user_id)
                    try:
                        await client.disconnect()
                    except Exception as e:
                        logger.warning(f"Error disconnecting idle client: {e}")
                    if user_id in self._last_used:
                        del self._last_used[user_id]
                    logger.debug(f"Cleaned up idle client for user {user_id}")

    @property
    def active_clients(self) -> int:
        """Number of currently cached clients."""
        return len(self._clients)


# Global client pool instance
client_pool = ClientPool()
