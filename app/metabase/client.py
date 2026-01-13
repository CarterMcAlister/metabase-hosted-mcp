"""HTTP client wrapper for Metabase API."""

from typing import Any

import httpx


class MetabaseClient:
    """HTTP client wrapper for Metabase API.

    Handles authentication and common request patterns.
    All clients connect to the same shared Metabase instance
    but with different API keys.
    """

    def __init__(self, base_url: str, api_key: str):
        """Initialize the Metabase client.

        Args:
            base_url: Base URL of the Metabase instance
            api_key: User's Metabase API key
        """
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self._client: httpx.AsyncClient | None = None

    async def connect(self) -> None:
        """Initialize the HTTP client."""
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"x-api-key": self.api_key},
            timeout=30.0,
        )

    async def disconnect(self) -> None:
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None

    @property
    def is_connected(self) -> bool:
        """Check if the client is connected."""
        return self._client is not None

    async def get(self, path: str, **kwargs) -> Any:
        """Make GET request to Metabase API.

        Args:
            path: API path (without /api prefix)
            **kwargs: Additional httpx request arguments

        Returns:
            JSON response from Metabase
        """
        if not self._client:
            raise RuntimeError("Client not connected")
        response = await self._client.get(f"/api{path}", **kwargs)
        response.raise_for_status()
        return response.json()

    async def post(self, path: str, json: dict | None = None, **kwargs) -> Any:
        """Make POST request to Metabase API.

        Args:
            path: API path (without /api prefix)
            json: JSON body to send
            **kwargs: Additional httpx request arguments

        Returns:
            JSON response from Metabase
        """
        if not self._client:
            raise RuntimeError("Client not connected")
        response = await self._client.post(f"/api{path}", json=json, **kwargs)
        response.raise_for_status()
        return response.json()

    async def put(self, path: str, json: dict | None = None, **kwargs) -> Any:
        """Make PUT request to Metabase API.

        Args:
            path: API path (without /api prefix)
            json: JSON body to send
            **kwargs: Additional httpx request arguments

        Returns:
            JSON response from Metabase
        """
        if not self._client:
            raise RuntimeError("Client not connected")
        response = await self._client.put(f"/api{path}", json=json, **kwargs)
        response.raise_for_status()
        return response.json()

    async def delete(self, path: str, **kwargs) -> Any:
        """Make DELETE request to Metabase API.

        Args:
            path: API path (without /api prefix)
            **kwargs: Additional httpx request arguments

        Returns:
            JSON response from Metabase (or None if no content)
        """
        if not self._client:
            raise RuntimeError("Client not connected")
        response = await self._client.delete(f"/api{path}", **kwargs)
        response.raise_for_status()
        return response.json() if response.content else None

    # Convenience methods for common operations

    async def get_current_user(self) -> dict:
        """Get the current authenticated user."""
        return await self.get("/user/current")

    async def get_databases(self) -> list[dict]:
        """Get all databases."""
        return await self.get("/database")

    async def get_collections(self) -> list[dict]:
        """Get all collections."""
        return await self.get("/collection")

    async def get_dashboards(self) -> list[dict]:
        """Get all dashboards."""
        return await self.get("/dashboard")

    async def get_cards(self) -> list[dict]:
        """Get all cards/questions."""
        return await self.get("/card")
