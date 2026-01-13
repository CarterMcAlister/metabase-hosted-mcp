"""Dashboard tools for Metabase MCP."""

import json

from app.metabase.client import MetabaseClient


async def get_dashboards(client: MetabaseClient) -> str:
    """Get list of all dashboards."""
    dashboards = await client.get("/dashboard")

    result = []
    for d in dashboards:
        result.append({
            "id": d["id"],
            "name": d["name"],
            "description": d.get("description"),
            "collection_id": d.get("collection_id"),
            "creator_id": d.get("creator_id"),
        })

    return json.dumps({"dashboards": result, "count": len(result)}, indent=2)


async def get_dashboard(client: MetabaseClient, dashboard_id: int) -> str:
    """Get details of a specific dashboard."""
    dashboard = await client.get(f"/dashboard/{dashboard_id}")

    # Extract card info
    cards = []
    for dashcard in dashboard.get("dashcards", []):
        card = dashcard.get("card", {})
        if card:
            cards.append({
                "dashcard_id": dashcard.get("id"),
                "card_id": card.get("id"),
                "name": card.get("name"),
                "display": card.get("display"),
                "row": dashcard.get("row"),
                "col": dashcard.get("col"),
                "size_x": dashcard.get("size_x"),
                "size_y": dashcard.get("size_y"),
            })

    return json.dumps({
        "id": dashboard["id"],
        "name": dashboard["name"],
        "description": dashboard.get("description"),
        "collection_id": dashboard.get("collection_id"),
        "created_at": dashboard.get("created_at"),
        "updated_at": dashboard.get("updated_at"),
        "cards": cards,
        "parameters": dashboard.get("parameters", []),
    }, indent=2)


async def create_dashboard(
    client: MetabaseClient,
    name: str,
    description: str | None = None,
    collection_id: int | None = None,
) -> str:
    """Create a new dashboard."""
    payload = {"name": name}
    if description:
        payload["description"] = description
    if collection_id:
        payload["collection_id"] = collection_id

    result = await client.post("/dashboard", json=payload)

    return json.dumps({
        "success": True,
        "dashboard_id": result["id"],
        "name": result["name"],
    }, indent=2)


async def update_dashboard(
    client: MetabaseClient,
    dashboard_id: int,
    name: str | None = None,
    description: str | None = None,
) -> str:
    """Update a dashboard."""
    payload = {}
    if name:
        payload["name"] = name
    if description is not None:
        payload["description"] = description

    result = await client.put(f"/dashboard/{dashboard_id}", json=payload)

    return json.dumps({
        "success": True,
        "dashboard_id": result["id"],
        "name": result["name"],
    }, indent=2)


async def delete_dashboard(client: MetabaseClient, dashboard_id: int) -> str:
    """Delete a dashboard."""
    await client.delete(f"/dashboard/{dashboard_id}")

    return json.dumps({
        "success": True,
        "dashboard_id": dashboard_id,
        "deleted": True,
    }, indent=2)


async def copy_dashboard(
    client: MetabaseClient,
    dashboard_id: int,
    name: str | None = None,
    collection_id: int | None = None,
) -> str:
    """Copy a dashboard to a new location."""
    payload = {}
    if name:
        payload["name"] = name
    if collection_id:
        payload["collection_id"] = collection_id

    result = await client.post(f"/dashboard/{dashboard_id}/copy", json=payload if payload else None)

    return json.dumps({
        "success": True,
        "original_dashboard_id": dashboard_id,
        "new_dashboard_id": result["id"],
        "name": result["name"],
    }, indent=2)


async def add_card_to_dashboard(
    client: MetabaseClient,
    dashboard_id: int,
    card_id: int,
    row: int = 0,
    col: int = 0,
    size_x: int = 4,
    size_y: int = 4,
) -> str:
    """Add a card to a dashboard."""
    payload = {
        "cardId": card_id,
        "row": row,
        "col": col,
        "size_x": size_x,
        "size_y": size_y,
    }

    result = await client.post(f"/dashboard/{dashboard_id}/cards", json=payload)

    return json.dumps({
        "success": True,
        "dashboard_id": dashboard_id,
        "dashcard_id": result.get("id"),
        "card_id": card_id,
    }, indent=2)


async def remove_card_from_dashboard(
    client: MetabaseClient,
    dashboard_id: int,
    dashcard_id: int,
) -> str:
    """Remove a card from a dashboard."""
    await client.delete(f"/dashboard/{dashboard_id}/cards", params={"dashcardId": dashcard_id})

    return json.dumps({
        "success": True,
        "dashboard_id": dashboard_id,
        "dashcard_id": dashcard_id,
        "removed": True,
    }, indent=2)
