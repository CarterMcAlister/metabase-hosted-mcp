"""MCP server with Streamable HTTP transport."""

import logging

from fastapi import Request
from fastapi.responses import JSONResponse

from app.database import async_session_maker
from app.mcp.middleware import log_audit, validate_bearer_token
from app.metabase.client_pool import InvalidCredentialError, NoCredentialError, client_pool

logger = logging.getLogger(__name__)

# Import tools
from app.mcp.tools import cards, collections, dashboards, databases, groups, sql, users


async def handle_initialize(params: dict) -> dict:
    """Handle MCP initialize request."""
    return {
        "protocolVersion": "2024-11-05",
        "capabilities": {
            "tools": {},
        },
        "serverInfo": {
            "name": "metabase-mcp",
            "version": "1.0.0",
        },
    }


async def handle_tools_list() -> dict:
    """Handle MCP tools/list request."""
    tools = [
        # =====================
        # Collections
        # =====================
        {
            "name": "get_collections",
            "description": "Get list of all Metabase collections",
            "inputSchema": {
                "type": "object",
                "properties": {},
            },
        },
        {
            "name": "get_collection",
            "description": "Get details of a specific collection",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "collection_id": {"type": "integer", "description": "Collection ID"},
                },
                "required": ["collection_id"],
            },
        },
        {
            "name": "get_collection_items",
            "description": "Get items in a collection",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "collection_id": {"type": "integer", "description": "Collection ID"},
                },
                "required": ["collection_id"],
            },
        },
        {
            "name": "create_collection",
            "description": "Create a new collection",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Collection name"},
                    "description": {"type": "string", "description": "Collection description"},
                    "parent_id": {"type": "integer", "description": "Parent collection ID (optional)"},
                },
                "required": ["name"],
            },
        },
        {
            "name": "update_collection",
            "description": "Update a collection",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "collection_id": {"type": "integer", "description": "Collection ID"},
                    "name": {"type": "string", "description": "New name"},
                    "description": {"type": "string", "description": "New description"},
                },
                "required": ["collection_id"],
            },
        },
        {
            "name": "delete_collection",
            "description": "Delete a collection",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "collection_id": {"type": "integer", "description": "Collection ID"},
                },
                "required": ["collection_id"],
            },
        },
        # =====================
        # Cards/Questions
        # =====================
        {
            "name": "get_cards",
            "description": "Get list of all cards/questions",
            "inputSchema": {
                "type": "object",
                "properties": {},
            },
        },
        {
            "name": "get_card",
            "description": "Get details of a specific card/question",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "card_id": {"type": "integer", "description": "Card ID"},
                },
                "required": ["card_id"],
            },
        },
        {
            "name": "get_card_query_results",
            "description": "Execute a card's query and get results",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "card_id": {"type": "integer", "description": "Card ID"},
                    "parameters": {"type": "object", "description": "Query parameters (optional)"},
                },
                "required": ["card_id"],
            },
        },
        {
            "name": "create_card",
            "description": "Create a new card/question",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Card name"},
                    "database_id": {"type": "integer", "description": "Database ID to query"},
                    "query": {"type": "string", "description": "Native SQL query"},
                    "collection_id": {"type": "integer", "description": "Collection to save card in (optional)"},
                    "description": {"type": "string", "description": "Card description (optional)"},
                    "display": {"type": "string", "description": "Visualization type (table, bar, line, etc.)", "default": "table"},
                },
                "required": ["name", "database_id", "query"],
            },
        },
        {
            "name": "update_card",
            "description": "Update a card/question",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "card_id": {"type": "integer", "description": "Card ID"},
                    "name": {"type": "string", "description": "New name"},
                    "description": {"type": "string", "description": "New description"},
                    "query": {"type": "string", "description": "New SQL query"},
                },
                "required": ["card_id"],
            },
        },
        {
            "name": "delete_card",
            "description": "Delete a card/question",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "card_id": {"type": "integer", "description": "Card ID"},
                },
                "required": ["card_id"],
            },
        },
        {
            "name": "search_cards",
            "description": "Search for cards by name or description",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                },
                "required": ["query"],
            },
        },
        # =====================
        # Dashboards
        # =====================
        {
            "name": "get_dashboards",
            "description": "Get list of all dashboards",
            "inputSchema": {
                "type": "object",
                "properties": {},
            },
        },
        {
            "name": "get_dashboard",
            "description": "Get details of a specific dashboard",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "dashboard_id": {"type": "integer", "description": "Dashboard ID"},
                },
                "required": ["dashboard_id"],
            },
        },
        {
            "name": "create_dashboard",
            "description": "Create a new dashboard",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Dashboard name"},
                    "description": {"type": "string", "description": "Dashboard description"},
                    "collection_id": {"type": "integer", "description": "Collection to save dashboard in (optional)"},
                },
                "required": ["name"],
            },
        },
        {
            "name": "update_dashboard",
            "description": "Update a dashboard",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "dashboard_id": {"type": "integer", "description": "Dashboard ID"},
                    "name": {"type": "string", "description": "New name"},
                    "description": {"type": "string", "description": "New description"},
                },
                "required": ["dashboard_id"],
            },
        },
        {
            "name": "delete_dashboard",
            "description": "Delete a dashboard",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "dashboard_id": {"type": "integer", "description": "Dashboard ID"},
                },
                "required": ["dashboard_id"],
            },
        },
        {
            "name": "copy_dashboard",
            "description": "Copy a dashboard to a new location",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "dashboard_id": {"type": "integer", "description": "Dashboard ID to copy"},
                    "name": {"type": "string", "description": "Name for the copy"},
                    "collection_id": {"type": "integer", "description": "Destination collection ID (optional)"},
                },
                "required": ["dashboard_id"],
            },
        },
        {
            "name": "add_card_to_dashboard",
            "description": "Add a card to a dashboard",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "dashboard_id": {"type": "integer", "description": "Dashboard ID"},
                    "card_id": {"type": "integer", "description": "Card ID to add"},
                    "row": {"type": "integer", "description": "Row position", "default": 0},
                    "col": {"type": "integer", "description": "Column position", "default": 0},
                    "size_x": {"type": "integer", "description": "Width", "default": 4},
                    "size_y": {"type": "integer", "description": "Height", "default": 4},
                },
                "required": ["dashboard_id", "card_id"],
            },
        },
        {
            "name": "remove_card_from_dashboard",
            "description": "Remove a card from a dashboard",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "dashboard_id": {"type": "integer", "description": "Dashboard ID"},
                    "dashcard_id": {"type": "integer", "description": "Dashboard card ID to remove"},
                },
                "required": ["dashboard_id", "dashcard_id"],
            },
        },
        # =====================
        # Databases
        # =====================
        {
            "name": "get_databases",
            "description": "Get list of all database connections",
            "inputSchema": {
                "type": "object",
                "properties": {},
            },
        },
        {
            "name": "get_database",
            "description": "Get details of a specific database",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "database_id": {"type": "integer", "description": "Database ID"},
                },
                "required": ["database_id"],
            },
        },
        {
            "name": "get_database_metadata",
            "description": "Get metadata (tables, fields) for a database",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "database_id": {"type": "integer", "description": "Database ID"},
                },
                "required": ["database_id"],
            },
        },
        {
            "name": "sync_database",
            "description": "Trigger a sync of database schema",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "database_id": {"type": "integer", "description": "Database ID"},
                },
                "required": ["database_id"],
            },
        },
        {
            "name": "get_database_tables",
            "description": "Get list of tables in a database",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "database_id": {"type": "integer", "description": "Database ID"},
                },
                "required": ["database_id"],
            },
        },
        {
            "name": "get_table_fields",
            "description": "Get fields/columns for a table",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "table_id": {"type": "integer", "description": "Table ID"},
                },
                "required": ["table_id"],
            },
        },
        # =====================
        # Users
        # =====================
        {
            "name": "get_current_user",
            "description": "Get current authenticated user info",
            "inputSchema": {
                "type": "object",
                "properties": {},
            },
        },
        {
            "name": "get_users",
            "description": "Get list of all users",
            "inputSchema": {
                "type": "object",
                "properties": {},
            },
        },
        {
            "name": "get_user",
            "description": "Get details of a specific user",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "user_id": {"type": "integer", "description": "User ID"},
                },
                "required": ["user_id"],
            },
        },
        {
            "name": "create_user",
            "description": "Create a new user",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "email": {"type": "string", "description": "User email"},
                    "first_name": {"type": "string", "description": "First name"},
                    "last_name": {"type": "string", "description": "Last name"},
                },
                "required": ["email", "first_name", "last_name"],
            },
        },
        {
            "name": "update_user",
            "description": "Update a user",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "user_id": {"type": "integer", "description": "User ID"},
                    "first_name": {"type": "string", "description": "New first name"},
                    "last_name": {"type": "string", "description": "New last name"},
                    "email": {"type": "string", "description": "New email"},
                },
                "required": ["user_id"],
            },
        },
        {
            "name": "delete_user",
            "description": "Delete a user",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "user_id": {"type": "integer", "description": "User ID"},
                },
                "required": ["user_id"],
            },
        },
        # =====================
        # Groups
        # =====================
        {
            "name": "get_groups",
            "description": "Get list of all permission groups",
            "inputSchema": {
                "type": "object",
                "properties": {},
            },
        },
        {
            "name": "get_group",
            "description": "Get details of a specific group",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "group_id": {"type": "integer", "description": "Group ID"},
                },
                "required": ["group_id"],
            },
        },
        {
            "name": "create_group",
            "description": "Create a new permission group",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Group name"},
                },
                "required": ["name"],
            },
        },
        {
            "name": "delete_group",
            "description": "Delete a permission group",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "group_id": {"type": "integer", "description": "Group ID"},
                },
                "required": ["group_id"],
            },
        },
        {
            "name": "add_user_to_group",
            "description": "Add a user to a group",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "group_id": {"type": "integer", "description": "Group ID"},
                    "user_id": {"type": "integer", "description": "User ID"},
                },
                "required": ["group_id", "user_id"],
            },
        },
        {
            "name": "remove_user_from_group",
            "description": "Remove a user from a group",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "group_id": {"type": "integer", "description": "Group ID"},
                    "user_id": {"type": "integer", "description": "User ID"},
                },
                "required": ["group_id", "user_id"],
            },
        },
        # =====================
        # SQL Queries
        # =====================
        {
            "name": "execute_sql_query",
            "description": "Execute a native SQL query against a database",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "database_id": {"type": "integer", "description": "Database ID to query"},
                    "query": {"type": "string", "description": "SQL query to execute"},
                },
                "required": ["database_id", "query"],
            },
        },
        {
            "name": "get_query_results",
            "description": "Get results of a previously run query",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "query_hash": {"type": "string", "description": "Query hash from previous execution"},
                },
                "required": ["query_hash"],
            },
        },
        # =====================
        # Search
        # =====================
        {
            "name": "search",
            "description": "Search across all Metabase entities (dashboards, cards, collections)",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "models": {"type": "array", "items": {"type": "string"}, "description": "Filter by type: card, dashboard, collection, database, table"},
                },
                "required": ["query"],
            },
        },
    ]

    return {"tools": tools}


async def handle_tool_call(claude_user_id: str, params: dict) -> dict:
    """Handle MCP tools/call request."""
    tool_name = params.get("name")
    arguments = params.get("arguments", {})

    if not tool_name:
        raise ValueError("Missing tool name")

    # Get database session
    async with async_session_maker() as db:
        # Get user's Metabase client
        client = await client_pool.get_client(claude_user_id, db)

        # Route to appropriate tool handler
        # Collections
        if tool_name == "get_collections":
            result = await collections.get_collections(client)
        elif tool_name == "get_collection":
            result = await collections.get_collection(client, arguments["collection_id"])
        elif tool_name == "get_collection_items":
            result = await collections.get_collection_items(client, arguments["collection_id"])
        elif tool_name == "create_collection":
            result = await collections.create_collection(
                client,
                arguments["name"],
                arguments.get("description"),
                arguments.get("parent_id"),
            )
        elif tool_name == "update_collection":
            result = await collections.update_collection(
                client,
                arguments["collection_id"],
                arguments.get("name"),
                arguments.get("description"),
            )
        elif tool_name == "delete_collection":
            result = await collections.delete_collection(client, arguments["collection_id"])

        # Cards
        elif tool_name == "get_cards":
            result = await cards.get_cards(client)
        elif tool_name == "get_card":
            result = await cards.get_card(client, arguments["card_id"])
        elif tool_name == "get_card_query_results":
            result = await cards.get_card_query_results(
                client,
                arguments["card_id"],
                arguments.get("parameters"),
            )
        elif tool_name == "create_card":
            result = await cards.create_card(
                client,
                arguments["name"],
                arguments["database_id"],
                arguments["query"],
                arguments.get("collection_id"),
                arguments.get("description"),
                arguments.get("display", "table"),
            )
        elif tool_name == "update_card":
            result = await cards.update_card(
                client,
                arguments["card_id"],
                arguments.get("name"),
                arguments.get("description"),
                arguments.get("query"),
            )
        elif tool_name == "delete_card":
            result = await cards.delete_card(client, arguments["card_id"])
        elif tool_name == "search_cards":
            result = await cards.search_cards(client, arguments["query"])

        # Dashboards
        elif tool_name == "get_dashboards":
            result = await dashboards.get_dashboards(client)
        elif tool_name == "get_dashboard":
            result = await dashboards.get_dashboard(client, arguments["dashboard_id"])
        elif tool_name == "create_dashboard":
            result = await dashboards.create_dashboard(
                client,
                arguments["name"],
                arguments.get("description"),
                arguments.get("collection_id"),
            )
        elif tool_name == "update_dashboard":
            result = await dashboards.update_dashboard(
                client,
                arguments["dashboard_id"],
                arguments.get("name"),
                arguments.get("description"),
            )
        elif tool_name == "delete_dashboard":
            result = await dashboards.delete_dashboard(client, arguments["dashboard_id"])
        elif tool_name == "copy_dashboard":
            result = await dashboards.copy_dashboard(
                client,
                arguments["dashboard_id"],
                arguments.get("name"),
                arguments.get("collection_id"),
            )
        elif tool_name == "add_card_to_dashboard":
            result = await dashboards.add_card_to_dashboard(
                client,
                arguments["dashboard_id"],
                arguments["card_id"],
                arguments.get("row", 0),
                arguments.get("col", 0),
                arguments.get("size_x", 4),
                arguments.get("size_y", 4),
            )
        elif tool_name == "remove_card_from_dashboard":
            result = await dashboards.remove_card_from_dashboard(
                client,
                arguments["dashboard_id"],
                arguments["dashcard_id"],
            )

        # Databases
        elif tool_name == "get_databases":
            result = await databases.get_databases(client)
        elif tool_name == "get_database":
            result = await databases.get_database(client, arguments["database_id"])
        elif tool_name == "get_database_metadata":
            result = await databases.get_database_metadata(client, arguments["database_id"])
        elif tool_name == "sync_database":
            result = await databases.sync_database(client, arguments["database_id"])
        elif tool_name == "get_database_tables":
            result = await databases.get_database_tables(client, arguments["database_id"])
        elif tool_name == "get_table_fields":
            result = await databases.get_table_fields(client, arguments["table_id"])

        # Users
        elif tool_name == "get_current_user":
            result = await users.get_current_user(client)
        elif tool_name == "get_users":
            result = await users.get_users(client)
        elif tool_name == "get_user":
            result = await users.get_user(client, arguments["user_id"])
        elif tool_name == "create_user":
            result = await users.create_user(
                client,
                arguments["email"],
                arguments["first_name"],
                arguments["last_name"],
            )
        elif tool_name == "update_user":
            result = await users.update_user(
                client,
                arguments["user_id"],
                arguments.get("first_name"),
                arguments.get("last_name"),
                arguments.get("email"),
            )
        elif tool_name == "delete_user":
            result = await users.delete_user(client, arguments["user_id"])

        # Groups
        elif tool_name == "get_groups":
            result = await groups.get_groups(client)
        elif tool_name == "get_group":
            result = await groups.get_group(client, arguments["group_id"])
        elif tool_name == "create_group":
            result = await groups.create_group(client, arguments["name"])
        elif tool_name == "delete_group":
            result = await groups.delete_group(client, arguments["group_id"])
        elif tool_name == "add_user_to_group":
            result = await groups.add_user_to_group(
                client,
                arguments["group_id"],
                arguments["user_id"],
            )
        elif tool_name == "remove_user_from_group":
            result = await groups.remove_user_from_group(
                client,
                arguments["group_id"],
                arguments["user_id"],
            )

        # SQL
        elif tool_name == "execute_sql_query":
            result = await sql.execute_sql_query(
                client,
                arguments["database_id"],
                arguments["query"],
            )
        elif tool_name == "get_query_results":
            result = await sql.get_query_results(client, arguments["query_hash"])

        # Search
        elif tool_name == "search":
            result = await collections.search(
                client,
                arguments["query"],
                arguments.get("models"),
            )

        else:
            raise ValueError(f"Unknown tool: {tool_name}")

        # Log audit (success)
        resource_id = (
            arguments.get("card_id")
            or arguments.get("dashboard_id")
            or arguments.get("collection_id")
            or arguments.get("database_id")
            or arguments.get("user_id")
            or arguments.get("group_id")
        )
        resource_type = None
        if "card" in tool_name:
            resource_type = "card"
        elif "dashboard" in tool_name:
            resource_type = "dashboard"
        elif "collection" in tool_name:
            resource_type = "collection"
        elif "database" in tool_name or "table" in tool_name:
            resource_type = "database"
        elif "user" in tool_name:
            resource_type = "user"
        elif "group" in tool_name:
            resource_type = "group"

        await log_audit(
            claude_user_id,
            action=tool_name,
            tool_name=tool_name,
            resource_type=resource_type,
            resource_id=resource_id,
            success=True,
        )

        return {"content": [{"type": "text", "text": result}]}


async def handle_mcp_request_direct(request: Request) -> JSONResponse:
    """Handle MCP JSON-RPC requests directly (for use in main app)."""
    # Validate authentication
    auth_header = request.headers.get("Authorization")
    payload = await validate_bearer_token(auth_header)

    if not payload:
        return JSONResponse(
            status_code=401,
            content={
                "jsonrpc": "2.0",
                "error": {"code": -32001, "message": "Invalid or missing Bearer token"},
                "id": None,
            },
        )

    claude_user_id = payload["sub"]

    # Parse JSON-RPC request
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(
            status_code=400,
            content={
                "jsonrpc": "2.0",
                "error": {"code": -32700, "message": "Parse error"},
                "id": None,
            },
        )

    method = body.get("method", "")
    params = body.get("params", {})
    request_id = body.get("id")

    try:
        # Handle different MCP methods
        if method == "initialize":
            result = await handle_initialize(params)
        elif method == "tools/list":
            result = await handle_tools_list()
        elif method == "tools/call":
            result = await handle_tool_call(claude_user_id, params)
        else:
            return JSONResponse(
                content={
                    "jsonrpc": "2.0",
                    "error": {"code": -32601, "message": f"Method not found: {method}"},
                    "id": request_id,
                }
            )

        return JSONResponse(
            content={
                "jsonrpc": "2.0",
                "result": result,
                "id": request_id,
            }
        )

    except NoCredentialError:
        await log_audit(claude_user_id, "error", error_code="no_credential", success=False)
        return JSONResponse(
            status_code=401,
            content={
                "jsonrpc": "2.0",
                "error": {
                    "code": -32001,
                    "message": "Metabase API key not found. Please reconnect your account.",
                },
                "id": request_id,
            },
        )
    except InvalidCredentialError:
        await log_audit(claude_user_id, "error", error_code="invalid_credential", success=False)
        return JSONResponse(
            status_code=401,
            content={
                "jsonrpc": "2.0",
                "error": {
                    "code": -32002,
                    "message": "Metabase API key invalid. Please reconnect your account.",
                },
                "id": request_id,
            },
        )
    except Exception as e:
        logger.exception(f"Error handling MCP request: {e}")
        await log_audit(claude_user_id, "error", error_code=type(e).__name__, success=False)
        return JSONResponse(
            content={
                "jsonrpc": "2.0",
                "error": {"code": -32603, "message": str(e)},
                "id": request_id,
            }
        )
