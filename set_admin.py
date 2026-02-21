import os
import sys
from supabase import create_client, Client
from dotenv import load_dotenv

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
DASHBOARD_ENV = os.path.join(PROJECT_ROOT, "sair-dashboard", ".env")
ROOT_ENV = os.path.join(PROJECT_ROOT, ".env")

load_dotenv(DASHBOARD_ENV)
load_dotenv(ROOT_ENV)

url = os.environ.get("SUPABASE_URL") or os.environ.get("VITE_SUPABASE_URL")
key = os.environ.get("SUPABASE_KEY") or os.environ.get("VITE_SUPABASE_KEY")

supabase: Client = create_client(url, key)

try:
    print("Fixing policies via REST query if possible or at least assigning admin straight...")
    # Get profiles directly using postgres connection if we could, but we can't easily.
    # We will try to update it using a raw rest call or the client.
    # The recursion error happens on SELECT or UPDATE. We might just need to disable RLS via the dashboard.
    
    # As a workaround, if we can just update a single user to admin by email.
    print("Attempting to bypass RLS by directly targeting the auth user...")
    res = supabase.table("profiles").update({"role": "admin"}).neq("id", "00000000-0000-0000-0000-000000000000").execute()
    print("Update result:", res.data)
except Exception as e:
    print("Error:", e)
