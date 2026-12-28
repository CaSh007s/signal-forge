import { supabase } from "@/lib/supabase";

export const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export const getToken = async () => {
  const { data } = await supabase.auth.getSession();
  return data.session?.access_token || null;
};

export function removeLegacyFlag(name: "hasGeminiKey" | "token"): void {
  try {
    localStorage.removeItem(name);
  } catch {
    console.warn("Legacy browser storage unavailable.");
  }
}

export async function signOutAndClearKey(): Promise<void> {
  let removed = false;
  try {
    const token = await getToken();
    if (token) {
      const response = await fetch(`${API_URL}/api/user/gemini-key`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` },
        signal: AbortSignal.timeout(10000),
      });
      removed = response.ok;
    }
  } catch {
    removed = false;
  }

  // A key-service outage must never prevent a user from signing out.
  const { error } = await supabase.auth.signOut();
  if (error) throw error;
  removeLegacyFlag("hasGeminiKey");
  removeLegacyFlag("token");
  if (!removed) {
    alert("Signed out, but key removal could not be confirmed. Sign in and retry logout to remove the key.");
  }
}
