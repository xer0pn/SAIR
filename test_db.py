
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
    print("Testing if profiles are readable globally...")
    res = supabase.table("profiles").select("*").execute()
    print("Global read profiles:", res.data)
    
    print("If you see data above, RLS is successfully bypassed by the service key.")
    print("However, the frontend uses the ANON key, not the service key.")
    
except Exception as e:
    print("Error:", e)
