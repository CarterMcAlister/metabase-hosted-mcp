"""Collection tools for Metabase MCP."""

import json

from app.metabase.client import MetabaseClient


async def get_collections(client: MetabaseClient) -> str:
    """Get list of all collections."""
    collections = await client.get("/collection")

    result = []
    for c in collections:
        result.append({
            "id": c["id"],
            "name": c["name"],
            "description": c.get("description"),
            "parent_id": c.get("parent_id"),
            "location": c.get("location"),
        })

    return json.dumps({"collections": result, "count": len(result)}, indent=2)


async def get_collection(client: MetabaseClient, collection_id: int) -> str:
    """Get details of a specific collection."""
    collection = await client.get(f"/collection/{collection_id}")

    return json.dumps({
        "id": collection["id"],
        "name": collection["name"],
        "description": collection.get("description"),
        "parent_id": collection.get("parent_id"),
        "location": collection.get("location"),
        "personal_owner_id": collection.get("personal_owner_id"),
        "archived": collection.get("archived", False),
    }, indent=2)


async def get_collection_items(client: MetabaseClient, collection_id: int) -> str:
    """Get items in a collection."""
    items = await client.get(f"/collection/{collection_id}/items")

    result = []
    for item in items.get("data", []):
        result.append({
            "id": item["id"],
            "name": item["name"],
            "model": item["model"],
            "description": item.get("description"),
        })

    return json.dumps({
        "items": result,
        "count": len(result),
        "collection_id": collection_id,
    }, indent=2)


async def create_collection(
    client: MetabaseClient,
    name: str,
    description: str | None = None,
    parent_id: int | None = None,
) -> str:
    """Create a new collection."""
    payload = {"name": name}
    if description:
        payload["description"] = description
    if parent_id:
        payload["parent_id"] = parent_id

    result = await client.post("/collection", json=payload)

    return json.dumps({
        "success": True,
        "collection_id": result["id"],
        "name": result["name"],
    }, indent=2)


async def update_collection(
    client: MetabaseClient,
    collection_id: int,
    name: str | None = None,
    description: str | None = None,
) -> str:
    """Update a collection."""
    payload = {}
    if name:
        payload["name"] = name
    if description is not None:
        payload["description"] = description

    result = await client.put(f"/collection/{collection_id}", json=payload)

    return json.dumps({
        "success": True,
        "collection_id": result["id"],
        "name": result["name"],
    }, indent=2)


async def delete_collection(client: MetabaseClient, collection_id: int) -> str:
    """Delete a collection (archive it)."""
    # Metabase doesn't have a delete endpoint - we archive instead
    await client.put(f"/collection/{collection_id}", json={"archived": True})

    return json.dumps({
        "success": True,
        "collection_id": collection_id,
        "archived": True,
    }, indent=2)


async def search(
    client: MetabaseClient,
    query: str,
    models: list[str] | None = None,
) -> str:
    """Search across all Metabase entities."""
    params = {"q": query}
    if models:
        params["models"] = ",".join(models)

    results = await client.get("/search", params=params)

    items = []
    for item in results.get("data", []):
        items.append({
            "id": item["id"],
            "name": item["name"],
            "model": item["model"],
            "description": item.get("description"),
            "collection_name": item.get("collection_name"),
        })

    return json.dumps({
        "results": items,
        "count": len(items),
        "query": query,
    }, indent=2)
