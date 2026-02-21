import { createClient } from '@supabase/supabase-js';

// Access environment variables defined in .env (exposed via Vite)
// Vite uses import.meta.env for VITE_ prefixed variables
const supabaseUrl = import.meta.env.VITE_SUPABASE_URL;
const supabaseKey = import.meta.env.VITE_SUPABASE_KEY;

if (!supabaseUrl || !supabaseKey) {
    console.error("Missing Supabase URL or Key in environment variables");
}

export const supabase = createClient(supabaseUrl, supabaseKey);
