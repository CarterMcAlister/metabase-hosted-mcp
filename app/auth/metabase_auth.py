"""Metabase API key authentication flow - bridges OAuth with API key entry."""

import hashlib
import secrets
from datetime import datetime, timedelta

import httpx
from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.tokens import generate_authorization_code
from app.config import get_settings
from app.database import get_db
from app.metabase.credential_store import CredentialStore
from app.models.oauth import OAuthCode

router = APIRouter()
settings = get_settings()
templates = Jinja2Templates(directory="app/templates")


def _hash_api_key(api_key: str) -> str:
    """Hash an API key for lookup."""
    return hashlib.sha256(api_key.encode()).hexdigest()


async def _validate_api_key(api_key: str) -> dict:
    """Validate API key against shared Metabase instance.

    Returns Metabase user info if valid, raises exception otherwise.
    """
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{settings.metabase_url}/api/user/current",
            headers={"x-api-key": api_key},
            timeout=10.0,
        )
        if response.status_code != 200:
            raise ValueError("Invalid API key")
        return response.json()


@router.get("/api-key", response_class=HTMLResponse)
async def api_key_form(request: Request, oauth_state: str | None = None):
    """Display API key entry form."""
    if not oauth_state:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing oauth_state parameter",
        )

    # Verify oauth_state matches session
    session_state = request.session.get("oauth_state")
    if session_state != oauth_state:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid oauth_state",
        )

    return templates.TemplateResponse(
        "api_key.html",
        {
            "request": request,
            "oauth_state": oauth_state,
            "metabase_url": settings.metabase_url,
            "error": None,
        },
    )


@router.post("/api-key", response_class=HTMLResponse)
async def submit_api_key(
    request: Request,
    api_key: str = Form(...),
    display_name: str = Form(None),
    oauth_state: str = Form(...),
    db: AsyncSession = Depends(get_db),
):
    """Validate API key and complete authentication."""
    # Verify oauth_state matches session
    session_state = request.session.get("oauth_state")
    if session_state != oauth_state:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid oauth_state",
        )

    # Clean up API key
    api_key = api_key.strip()

    try:
        # Validate API key against Metabase
        user_info = await _validate_api_key(api_key)

        # Get OAuth params from session
        oauth_params = request.session.get("oauth_params")
        if not oauth_params:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing OAuth parameters",
            )

        # Generate unique user ID from Metabase user ID
        claude_user_id = f"mb_{user_info['id']}"

        # Encrypt and store API key
        credential_store = CredentialStore(db)
        await credential_store.save_credential(
            claude_user_id=claude_user_id,
            api_key=api_key,
            display_name=display_name or user_info.get("common_name") or user_info.get("email"),
        )

        # Generate authorization code
        auth_code = generate_authorization_code()
        oauth_code = OAuthCode(
            code=auth_code,
            client_id=oauth_params["client_id"],
            claude_user_id=claude_user_id,
            code_challenge=oauth_params["code_challenge"],
            code_challenge_method=oauth_params["code_challenge_method"],
            redirect_uri=oauth_params["redirect_uri"],
            scopes=oauth_params["scope"],
            expires_at=datetime.utcnow() + timedelta(minutes=10),
        )
        db.add(oauth_code)
        await db.commit()

        # Clear session
        request.session.clear()

        # Redirect back to Claude with authorization code
        redirect_uri = oauth_params["redirect_uri"]
        state = oauth_params["state"]
        return RedirectResponse(
            url=f"{redirect_uri}?code={auth_code}&state={state}",
            status_code=status.HTTP_302_FOUND,
        )

    except ValueError as e:
        return templates.TemplateResponse(
            "api_key.html",
            {
                "request": request,
                "oauth_state": oauth_state,
                "metabase_url": settings.metabase_url,
                "error": "Invalid API key. Please check your key and try again.",
            },
        )
    except httpx.TimeoutException:
        return templates.TemplateResponse(
            "api_key.html",
            {
                "request": request,
                "oauth_state": oauth_state,
                "metabase_url": settings.metabase_url,
                "error": "Could not connect to Metabase. Please try again.",
            },
        )
    except Exception as e:
        return templates.TemplateResponse(
            "api_key.html",
            {
                "request": request,
                "oauth_state": oauth_state,
                "metabase_url": settings.metabase_url,
                "error": f"An error occurred: {str(e)}",
            },
        )
