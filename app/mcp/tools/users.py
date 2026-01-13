"""User tools for Metabase MCP."""

import json

from app.metabase.client import MetabaseClient


async def get_current_user(client: MetabaseClient) -> str:
    """Get current authenticated user info."""
    user = await client.get("/user/current")

    return json.dumps({
        "id": user["id"],
        "email": user.get("email"),
        "first_name": user.get("first_name"),
        "last_name": user.get("last_name"),
        "common_name": user.get("common_name"),
        "is_superuser": user.get("is_superuser", False),
        "is_active": user.get("is_active", True),
        "date_joined": user.get("date_joined"),
        "last_login": user.get("last_login"),
    }, indent=2)


async def get_users(client: MetabaseClient) -> str:
    """Get list of all users."""
    users = await client.get("/user")

    result = []
    for u in users.get("data", users) if isinstance(users, dict) else users:
        result.append({
            "id": u["id"],
            "email": u.get("email"),
            "first_name": u.get("first_name"),
            "last_name": u.get("last_name"),
            "common_name": u.get("common_name"),
            "is_superuser": u.get("is_superuser", False),
            "is_active": u.get("is_active", True),
        })

    return json.dumps({"users": result, "count": len(result)}, indent=2)


async def get_user(client: MetabaseClient, user_id: int) -> str:
    """Get details of a specific user."""
    user = await client.get(f"/user/{user_id}")

    return json.dumps({
        "id": user["id"],
        "email": user.get("email"),
        "first_name": user.get("first_name"),
        "last_name": user.get("last_name"),
        "common_name": user.get("common_name"),
        "is_superuser": user.get("is_superuser", False),
        "is_active": user.get("is_active", True),
        "date_joined": user.get("date_joined"),
        "last_login": user.get("last_login"),
        "group_ids": user.get("group_ids", []),
    }, indent=2)


async def create_user(
    client: MetabaseClient,
    email: str,
    first_name: str,
    last_name: str,
) -> str:
    """Create a new user."""
    payload = {
        "email": email,
        "first_name": first_name,
        "last_name": last_name,
    }

    result = await client.post("/user", json=payload)

    return json.dumps({
        "success": True,
        "user_id": result["id"],
        "email": result.get("email"),
    }, indent=2)


async def update_user(
    client: MetabaseClient,
    user_id: int,
    first_name: str | None = None,
    last_name: str | None = None,
    email: str | None = None,
) -> str:
    """Update a user."""
    payload = {}
    if first_name:
        payload["first_name"] = first_name
    if last_name:
        payload["last_name"] = last_name
    if email:
        payload["email"] = email

    result = await client.put(f"/user/{user_id}", json=payload)

    return json.dumps({
        "success": True,
        "user_id": result["id"],
        "email": result.get("email"),
    }, indent=2)


async def delete_user(client: MetabaseClient, user_id: int) -> str:
    """Delete a user (deactivate)."""
    await client.delete(f"/user/{user_id}")

    return json.dumps({
        "success": True,
        "user_id": user_id,
        "deleted": True,
    }, indent=2)
