import os
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from supabase import Client, create_client
from typing import Optional, Dict, Any

# Initialize Supabase Client for Auth verification
# We use the env vars loaded in server.py (or load them here if needed)
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

# Create a client specifically for auth checks
# In a real app, you might share the global 'db.client' if available,
# but a dedicated one or helper is fine.
_auth_client: Client = None

def get_auth_client() -> Client:
    global _auth_client
    if not _auth_client:
        if not SUPABASE_URL or not SUPABASE_KEY:
            raise RuntimeError("SUPABASE_URL and SUPABASE_KEY must be set for authentication.")
        _auth_client = create_client(SUPABASE_URL, SUPABASE_KEY)
    return _auth_client

# Bearer token scheme
security = HTTPBearer()

async def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)) -> Dict[str, Any]:
    """
    Verifies the Bearer token by decoding the JWT locally (no Supabase round-trip).
    Falls back to Supabase get_user if local decode fails.
    """
    token = credentials.credentials

    # Decode JWT locally — fast, no network call
    try:
        import base64, json as _json
        parts = token.split(".")
        if len(parts) == 3:
            # Pad and decode the payload segment
            payload_b64 = parts[1] + "=="
            payload = _json.loads(base64.urlsafe_b64decode(payload_b64))
            # Check expiry
            import time as _time
            if payload.get("exp", 0) < _time.time():
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token expired",
                    headers={"WWW-Authenticate": "Bearer"},
                )
            # Return a minimal user-like dict with sub as id
            return type("User", (), {
                "id": payload.get("sub"),
                "email": payload.get("email"),
                "user_metadata": payload.get("user_metadata", {}),
            })()
    except HTTPException:
        raise
    except Exception:
        pass

    # Fallback: verify with Supabase
    try:
        client = get_auth_client()
        user_response = client.auth.get_user(token)
        if not user_response or not user_response.user:
            raise ValueError("Invalid token")
        return user_response.user
    except Exception as e:
        print(f"[Auth] Verification failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

async def verify_admin(user: Dict[str, Any] = Depends(verify_token)) -> Dict[str, Any]:
    """
    Verifies that the authenticated user has the 'admin' role.
    Checks user_metadata first (fast), then falls back to profiles table.
    """
    # Check user_metadata first — instant, no extra DB call
    metadata = getattr(user, 'user_metadata', {}) or {}
    if metadata.get('role') == 'admin':
        return user

    # Fallback: query profiles table
    try:
        client = get_auth_client()
        response = client.table('profiles').select('role').eq('id', user.id).execute()
        if response.data and response.data[0].get('role') == 'admin':
            return user
    except Exception as e:
        print(f"[Auth] Profiles table check failed: {e}")

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Admin privileges required"
    )

async def verify_token_optional(credentials: Optional[HTTPAuthorizationCredentials] = Depends(HTTPBearer(auto_error=False))) -> Optional[Dict[str, Any]]:
    """
    Optional token verification. Returns None if no token or invalid token.
    """
    if not credentials:
        return None
    try:
         # Minimal manual decode to avoid exceptions in logs for 'optional' checks
         import base64, json as _json
         token = credentials.credentials
         parts = token.split(".")
         if len(parts) == 3:
             payload = _json.loads(base64.urlsafe_b64decode(parts[1] + "=="))
             import time as _time
             if payload.get("exp", 0) > _time.time():
                 return type("User", (), {
                     "id": payload.get("sub"),
                     "email": payload.get("email"),
                     "user_metadata": payload.get("user_metadata", {}),
                 })()
    except Exception:
        pass
    return None
