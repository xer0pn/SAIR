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
    Verifies the Bearer token using Supabase Auth.
    Returns the user data if valid, raises HTTPException otherwise.
    """
    token = credentials.credentials
    client = get_auth_client()

    try:
        # verify_token is not a direct method in recent supabase-py, 
        # we usually use get_user(token) to validate the session.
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
    This assumes 'role' is stored in user_metadata or we query the profiles table.
    """
    try:
        # Check metadata first (fastest) if we put role there
        # Note: In our init_rbac.sql we put role in the profiles table.
        # So we might need to query public.profiles.
        
        # Option A: Trust metadata if we sync it
        # role = user.user_metadata.get('role', 'operator')
        
        # Option B: Query profiles table (Safer/SSOT)
        client = get_auth_client()
        # We need a service role client to query profiles if RLS blocks reading others,
        # BUT 'authenticated' users can read their OWN profile.
        # However, to check if *I* am admin, I essentially just check my profile.
        
        response = client.table('profiles').select('role').eq('id', user.id).single()
        
        if response.data and response.data.get('role') == 'admin':
             return user
        
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required"
        )
        
    except Exception as e:
        print(f"[Auth] Admin check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required"
        )
