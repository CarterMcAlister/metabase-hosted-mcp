"""SQL query tools for Metabase MCP."""

import json
import hashlib

from app.metabase.client import MetabaseClient


async def execute_sql_query(
    client: MetabaseClient,
    database_id: int,
    query: str,
) -> str:
    """Execute a native SQL query against a database."""
    payload = {
        "database": database_id,
        "type": "native",
        "native": {
            "query": query,
        },
    }

    result = await client.post("/dataset", json=payload)

    # Format results
    columns = [col["name"] for col in result.get("data", {}).get("cols", [])]
    rows = result.get("data", {}).get("rows", [])

    # Generate a query hash for potential result retrieval
    query_hash = hashlib.md5(f"{database_id}:{query}".encode()).hexdigest()[:16]

    return json.dumps({
        "columns": columns,
        "rows": rows[:100],  # Limit rows in response
        "row_count": len(rows),
        "truncated": len(rows) > 100,
        "database_id": database_id,
        "query_hash": query_hash,
    }, indent=2)


async def get_query_results(client: MetabaseClient, query_hash: str) -> str:
    """Get results of a previously run query.

    Note: Metabase doesn't have a direct query cache API.
    This is a placeholder for potential future implementation.
    """
    return json.dumps({
        "error": "Query result caching not implemented. Please re-run the query.",
        "query_hash": query_hash,
    }, indent=2)
