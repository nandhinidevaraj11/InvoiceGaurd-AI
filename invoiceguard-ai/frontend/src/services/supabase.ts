import { createClient } from "@supabase/supabase-js";

const url = import.meta.env.VITE_SUPABASE_URL;
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY;

// Used for sign-in only. All invoice data goes through the FastAPI backend.
export const supabase = url && key ? createClient(url, key) : null;
