import { API_URL } from "@/lib/auth";
import { supabase } from "@/lib/supabase";

export async function downloadArchive(userId: string): Promise<void> {
  const { data: { session }, error } = await supabase.auth.getSession();
  if (error || !session || session.user.id !== userId) {
    throw new Error("Archive session unavailable");
  }

  const response = await fetch(`${API_URL}/api/reports`, {
    headers: { Authorization: `Bearer ${session.access_token}` },
    cache: "no-store",
  });
  if (!response.ok) throw new Error("Could not load reports");
  const reports: unknown = await response.json();
  if (!Array.isArray(reports)) throw new Error("Invalid report list");

  const { id, email, created_at, user_metadata } = session.user;
  // Supabase user metadata also holds the encrypted Gemini key.
  const metadata: Record<string, string> = {};
  for (const field of ["full_name", "avatar_style", "global_currency"]) {
    const value: unknown = user_metadata[field];
    if (typeof value === "string") metadata[field] = value;
  }

  const exportData = {
    identity: { id, email, created_at, metadata },
    archive: reports,
    timestamp: new Date().toISOString(),
  };
  const blob = new Blob([JSON.stringify(exportData, null, 2)], {
    type: "application/json",
  });
  const link = document.createElement("a");
  const url = URL.createObjectURL(blob);
  try {
    link.href = url;
    link.download = `signalforge_archive_${id.slice(0, 8)}.json`;
    document.body.appendChild(link);
    link.click();
  } finally {
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}
