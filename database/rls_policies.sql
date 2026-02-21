-- ============================================
-- SAIR Project - Row Level Security Policies
-- ============================================

-- Enable RLS on all main tables
ALTER TABLE cameras ENABLE ROW LEVEL SECURITY;
ALTER TABLE incidents ENABLE ROW LEVEL SECURITY;
ALTER TABLE signals ENABLE ROW LEVEL SECURITY;
ALTER TABLE settings ENABLE ROW LEVEL SECURITY;

-- Helper function to check if user is admin
CREATE OR REPLACE FUNCTION public.is_admin()
RETURNS BOOLEAN AS $$
BEGIN
  RETURN EXISTS (
    SELECT 1 FROM public.profiles
    WHERE id = auth.uid() AND role = 'admin'
  );
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;


-- ============================================
-- CAMERAS POLICIES
-- ============================================
-- Read: All authenticated users (Operators + Admins)
CREATE POLICY "Enable read access for all users"
ON cameras FOR SELECT
TO authenticated
USING (true);

-- Write: Admins only
CREATE POLICY "Enable write access for admins only"
ON cameras FOR ALL
TO authenticated
USING (public.is_admin());


-- ============================================
-- SIGNALS POLICIES
-- ============================================
-- Read: All authenticated users
CREATE POLICY "Enable read access for all users"
ON signals FOR SELECT
TO authenticated
USING (true);

-- Write: Admins only
CREATE POLICY "Enable write access for admins only"
ON signals FOR ALL
TO authenticated
USING (public.is_admin());


-- ============================================
-- INCIDENTS POLICIES
-- ============================================
-- Read: All authenticated users
CREATE POLICY "Enable read access for all users"
ON incidents FOR SELECT
TO authenticated
USING (true);

-- Write: All authenticated users (Operators can resolve accidents, System triggers them)
-- Note: Ideally backend uses service_role key which bypasses RLS,
-- but if we want operators to resolve incidents from UI, they need WRITE access.
CREATE POLICY "Enable insert for all authenticated users"
ON incidents FOR INSERT
TO authenticated
WITH CHECK (true);

CREATE POLICY "Enable update for all authenticated users"
ON incidents FOR UPDATE
TO authenticated
USING (true);


-- ============================================
-- SETTINGS POLICIES
-- ============================================
-- Read: All authenticated users
CREATE POLICY "Enable read access for all users"
ON settings FOR SELECT
TO authenticated
USING (true);

-- Write: Admins only
CREATE POLICY "Enable write access for admins only"
ON settings FOR ALL
TO authenticated
USING (public.is_admin());
