"""Group tools for Metabase MCP."""

import json

from app.metabase.client import MetabaseClient


async def get_groups(client: MetabaseClient) -> str:
    """Get list of all permission groups."""
    groups = await client.get("/permissions/group")

    result = []
    for g in groups:
        result.append({
            "id": g["id"],
            "name": g["name"],
            "member_count": g.get("member_count", 0),
        })

    return json.dumps({"groups": result, "count": len(result)}, indent=2)


async def get_group(client: MetabaseClient, group_id: int) -> str:
    """Get details of a specific group."""
    group = await client.get(f"/permissions/group/{group_id}")

    members = []
    for m in group.get("members", []):
        members.append({
            "id": m["id"],
            "email": m.get("email"),
            "first_name": m.get("first_name"),
            "last_name": m.get("last_name"),
        })

    return json.dumps({
        "id": group["id"],
        "name": group["name"],
        "members": members,
        "member_count": len(members),
    }, indent=2)


async def create_group(client: MetabaseClient, name: str) -> str:
    """Create a new permission group."""
    result = await client.post("/permissions/group", json={"name": name})

    return json.dumps({
        "success": True,
        "group_id": result["id"],
        "name": result["name"],
    }, indent=2)


async def delete_group(client: MetabaseClient, group_id: int) -> str:
    """Delete a permission group."""
    await client.delete(f"/permissions/group/{group_id}")

    return json.dumps({
        "success": True,
        "group_id": group_id,
        "deleted": True,
    }, indent=2)


async def add_user_to_group(
    client: MetabaseClient,
    group_id: int,
    user_id: int,
) -> str:
    """Add a user to a group."""
    await client.post(
        "/permissions/membership",
        json={"group_id": group_id, "user_id": user_id},
    )

    return json.dumps({
        "success": True,
        "group_id": group_id,
        "user_id": user_id,
        "added": True,
    }, indent=2)


async def remove_user_from_group(
    client: MetabaseClient,
    group_id: int,
    user_id: int,
) -> str:
    """Remove a user from a group."""
    # Need to find the membership ID first
    group = await client.get(f"/permissions/group/{group_id}")

    membership_id = None
    for m in group.get("members", []):
        if m.get("id") == user_id or m.get("user_id") == user_id:
            membership_id = m.get("membership_id")
            break

    if membership_id:
        await client.delete(f"/permissions/membership/{membership_id}")

    return json.dumps({
        "success": True,
        "group_id": group_id,
        "user_id": user_id,
        "removed": True,
    }, indent=2)
