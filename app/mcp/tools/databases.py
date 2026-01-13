"""Database tools for Metabase MCP."""

import json

from app.metabase.client import MetabaseClient


async def get_databases(client: MetabaseClient) -> str:
    """Get list of all database connections."""
    databases = await client.get("/database")

    result = []
    for db in databases.get("data", databases) if isinstance(databases, dict) else databases:
        result.append({
            "id": db["id"],
            "name": db["name"],
            "engine": db.get("engine"),
            "description": db.get("description"),
            "is_sample": db.get("is_sample", False),
        })

    return json.dumps({"databases": result, "count": len(result)}, indent=2)


async def get_database(client: MetabaseClient, database_id: int) -> str:
    """Get details of a specific database."""
    database = await client.get(f"/database/{database_id}")

    return json.dumps({
        "id": database["id"],
        "name": database["name"],
        "engine": database.get("engine"),
        "description": database.get("description"),
        "is_sample": database.get("is_sample", False),
        "features": database.get("features", []),
        "created_at": database.get("created_at"),
        "updated_at": database.get("updated_at"),
    }, indent=2)


async def get_database_metadata(client: MetabaseClient, database_id: int) -> str:
    """Get metadata (tables, fields) for a database."""
    metadata = await client.get(f"/database/{database_id}/metadata")

    tables = []
    for table in metadata.get("tables", []):
        fields = []
        for field in table.get("fields", []):
            fields.append({
                "id": field["id"],
                "name": field["name"],
                "display_name": field.get("display_name"),
                "base_type": field.get("base_type"),
                "semantic_type": field.get("semantic_type"),
            })

        tables.append({
            "id": table["id"],
            "name": table["name"],
            "display_name": table.get("display_name"),
            "schema": table.get("schema"),
            "fields": fields,
        })

    return json.dumps({
        "database_id": database_id,
        "database_name": metadata.get("name"),
        "tables": tables,
        "table_count": len(tables),
    }, indent=2)


async def sync_database(client: MetabaseClient, database_id: int) -> str:
    """Trigger a sync of database schema."""
    await client.post(f"/database/{database_id}/sync_schema")

    return json.dumps({
        "success": True,
        "database_id": database_id,
        "message": "Database sync initiated",
    }, indent=2)


async def get_database_tables(client: MetabaseClient, database_id: int) -> str:
    """Get list of tables in a database."""
    # Use metadata endpoint and extract just tables
    metadata = await client.get(f"/database/{database_id}/metadata")

    tables = []
    for table in metadata.get("tables", []):
        tables.append({
            "id": table["id"],
            "name": table["name"],
            "display_name": table.get("display_name"),
            "schema": table.get("schema"),
            "rows": table.get("rows"),
        })

    return json.dumps({
        "database_id": database_id,
        "tables": tables,
        "count": len(tables),
    }, indent=2)


async def get_table_fields(client: MetabaseClient, table_id: int) -> str:
    """Get fields/columns for a table."""
    table = await client.get(f"/table/{table_id}/query_metadata")

    fields = []
    for field in table.get("fields", []):
        fields.append({
            "id": field["id"],
            "name": field["name"],
            "display_name": field.get("display_name"),
            "base_type": field.get("base_type"),
            "semantic_type": field.get("semantic_type"),
            "description": field.get("description"),
            "database_required": field.get("database_required", False),
        })

    return json.dumps({
        "table_id": table_id,
        "table_name": table.get("name"),
        "fields": fields,
        "count": len(fields),
    }, indent=2)
