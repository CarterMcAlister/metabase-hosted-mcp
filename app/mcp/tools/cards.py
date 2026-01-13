"""Card/question tools for Metabase MCP."""

import json

from app.metabase.client import MetabaseClient


async def get_cards(client: MetabaseClient) -> str:
    """Get list of all cards/questions."""
    cards = await client.get("/card")

    result = []
    for c in cards:
        result.append({
            "id": c["id"],
            "name": c["name"],
            "description": c.get("description"),
            "display": c.get("display"),
            "collection_id": c.get("collection_id"),
            "database_id": c.get("database_id"),
            "creator_id": c.get("creator_id"),
        })

    return json.dumps({"cards": result, "count": len(result)}, indent=2)


async def get_card(client: MetabaseClient, card_id: int) -> str:
    """Get details of a specific card/question."""
    card = await client.get(f"/card/{card_id}")

    return json.dumps({
        "id": card["id"],
        "name": card["name"],
        "description": card.get("description"),
        "display": card.get("display"),
        "collection_id": card.get("collection_id"),
        "database_id": card.get("database_id"),
        "query_type": card.get("query_type"),
        "dataset_query": card.get("dataset_query"),
        "visualization_settings": card.get("visualization_settings"),
        "created_at": card.get("created_at"),
        "updated_at": card.get("updated_at"),
    }, indent=2)


async def get_card_query_results(
    client: MetabaseClient,
    card_id: int,
    parameters: dict | None = None,
) -> str:
    """Execute a card's query and get results."""
    payload = {}
    if parameters:
        payload["parameters"] = parameters

    result = await client.post(f"/card/{card_id}/query", json=payload if payload else None)

    # Format results
    columns = [col["name"] for col in result.get("data", {}).get("cols", [])]
    rows = result.get("data", {}).get("rows", [])

    return json.dumps({
        "columns": columns,
        "rows": rows[:100],  # Limit rows in response
        "row_count": len(rows),
        "truncated": len(rows) > 100,
        "card_id": card_id,
    }, indent=2)


async def create_card(
    client: MetabaseClient,
    name: str,
    database_id: int,
    query: str,
    collection_id: int | None = None,
    description: str | None = None,
    display: str = "table",
) -> str:
    """Create a new card/question with a native SQL query."""
    payload = {
        "name": name,
        "display": display,
        "dataset_query": {
            "type": "native",
            "database": database_id,
            "native": {
                "query": query,
            },
        },
        "visualization_settings": {},
    }

    if collection_id:
        payload["collection_id"] = collection_id
    if description:
        payload["description"] = description

    result = await client.post("/card", json=payload)

    return json.dumps({
        "success": True,
        "card_id": result["id"],
        "name": result["name"],
    }, indent=2)


async def update_card(
    client: MetabaseClient,
    card_id: int,
    name: str | None = None,
    description: str | None = None,
    query: str | None = None,
) -> str:
    """Update a card/question."""
    payload = {}
    if name:
        payload["name"] = name
    if description is not None:
        payload["description"] = description
    if query:
        # Get current card to preserve database_id
        current = await client.get(f"/card/{card_id}")
        database_id = current.get("database_id")
        payload["dataset_query"] = {
            "type": "native",
            "database": database_id,
            "native": {
                "query": query,
            },
        }

    result = await client.put(f"/card/{card_id}", json=payload)

    return json.dumps({
        "success": True,
        "card_id": result["id"],
        "name": result["name"],
    }, indent=2)


async def delete_card(client: MetabaseClient, card_id: int) -> str:
    """Delete a card/question."""
    await client.delete(f"/card/{card_id}")

    return json.dumps({
        "success": True,
        "card_id": card_id,
        "deleted": True,
    }, indent=2)


async def search_cards(client: MetabaseClient, query: str) -> str:
    """Search for cards by name or description."""
    results = await client.get("/search", params={"q": query, "models": "card"})

    cards = []
    for item in results.get("data", []):
        cards.append({
            "id": item["id"],
            "name": item["name"],
            "description": item.get("description"),
            "collection_name": item.get("collection_name"),
        })

    return json.dumps({
        "cards": cards,
        "count": len(cards),
        "query": query,
    }, indent=2)
