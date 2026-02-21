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

sql = """
-- First drop the buggy function and policies
DROP POLICY IF EXISTS "Admins can view all profiles" ON public.profiles;
DROP POLICY IF EXISTS "Admins can insert/update/delete profiles" ON public.profiles;

-- Redefine is_admin safely so it doesn't cause recursion when checking profiles
CREATE OR REPLACE FUNCTION public.is_admin()
RETURNS BOOLEAN AS $$
DECLARE
  user_role text;
BEGIN
  -- Need to fetch the role without triggering RLS recursively.
  -- You can use security definer to bypass RLS inside the function
  SELECT role INTO user_role FROM public.profiles WHERE id = auth.uid() LIMIT 1;
  RETURN user_role = 'admin';
END;
$$ LANGUAGE plpgsql SECURITY DEFINER SET search_path = public;

-- Recreate policies using the safe function
CREATE POLICY "Admins can view all profiles"
  ON public.profiles FOR SELECT
  USING (public.is_admin());

CREATE POLICY "Admins can insert/update/delete profiles"
  ON public.profiles FOR ALL
  USING (public.is_admin());
"""

try:
    print("Executing raw SQL to fix RLS policies...")
    # There is no direct way to run raw SQL via the standard supabase-py client 
    # except via postgres connection or rpc.
    # We will try rpc. First, we need an RPC function to execute arbitrary SQL, which is unlikely to exist.
    print("Cannot easily execute raw SQL via REST client.")
    print("I will instruct you to run this SQL manually.")
except Exception as e:
    print("Error:", e)
