"""Main FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.sessions import SessionMiddleware

from app.auth.oauth import router as oauth_router
from app.auth.metabase_auth import router as metabase_auth_router
from app.config import get_settings
from app.database import init_db
from app.mcp.server import handle_mcp_request_direct
from app.metabase.client_pool import client_pool

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    logger.info("Starting Metabase MCP server...")
    await init_db()
    await client_pool.start()
    logger.info("Metabase MCP server started")

    yield

    # Shutdown
    logger.info("Shutting down Metabase MCP server...")
    await client_pool.stop()
    logger.info("Metabase MCP server stopped")


# Create main FastAPI app
app = FastAPI(
    title="Metabase MCP Server",
    description="Hosted Metabase MCP server for Claude Teams",
    version="1.0.0",
    lifespan=lifespan,
)

# Add session middleware for OAuth state management
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.jwt_secret,
    session_cookie="metabase_mcp_session",
    max_age=3600,  # 1 hour
    same_site="lax",
    https_only=settings.base_url.startswith("https"),
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://claude.ai", "https://claude.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Include OAuth routes
app.include_router(oauth_router, tags=["OAuth"])

# Include Metabase auth routes
app.include_router(metabase_auth_router, prefix="/auth", tags=["Metabase Auth"])


# OAuth Protected Resource Metadata (RFC 9728)
# Claude looks for this to discover the authorization server
@app.get("/.well-known/oauth-protected-resource")
@app.get("/.well-known/oauth-protected-resource/{path:path}")
async def oauth_protected_resource(path: str = ""):
    """OAuth 2.0 Protected Resource Metadata."""
    return {
        "resource": settings.base_url,
        "authorization_servers": [settings.base_url],
        "scopes_supported": ["metabase:read", "metabase:write", "metabase:admin"],
        "bearer_methods_supported": ["header"],
    }


# MCP endpoint - handle both with and without trailing slash
@app.post("/mcp")
@app.post("/mcp/")
async def mcp_endpoint(request: Request):
    """Handle MCP JSON-RPC requests."""
    return await handle_mcp_request_direct(request)


@app.get("/")
async def root():
    """Root endpoint with server info."""
    return {
        "name": "Metabase MCP Server",
        "version": "1.0.0",
        "mcp_endpoint": f"{settings.base_url}/mcp",
        "oauth_metadata": f"{settings.base_url}/.well-known/oauth-authorization-server",
    }


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "active_metabase_clients": client_pool.active_clients,
    }


@app.get("/me")
async def get_me(request: Request):
    """Get current user's connection status.

    Requires Bearer token authentication.
    """
    from app.mcp.middleware import validate_bearer_token
    from app.database import async_session_maker
    from app.metabase.credential_store import CredentialStore

    auth_header = request.headers.get("Authorization")
    payload = await validate_bearer_token(auth_header)

    if not payload:
        return JSONResponse(
            status_code=401,
            content={"error": "Invalid or missing Bearer token"},
        )

    claude_user_id = payload["sub"]

    # Check if user has an active credential
    async with async_session_maker() as db:
        credential_store = CredentialStore(db)
        credential = await credential_store.get_credential(claude_user_id)

        if not credential:
            return {"connected": False}

        # Try to get Metabase user info
        try:
            client = await client_pool.get_client(claude_user_id, db)
            me = await client.get_current_user()
            return {
                "connected": True,
                "metabase_user": {
                    "id": me["id"],
                    "email": me.get("email"),
                    "common_name": me.get("common_name"),
                },
            }
        except Exception:
            return {
                "connected": True,
                "metabase_user": None,
                "note": "Could not fetch Metabase user info",
            }


# Error handlers
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler."""
    logger.exception(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error"},
    )
