"use client";

import React, {
  createContext,
  useContext,
  useEffect,
  useState,
  useCallback,
  useRef,
} from "react";
import { supabase } from "@/lib/supabase";
import { User } from "@supabase/supabase-js";
import { useRouter, usePathname } from "next/navigation";

interface UserContextType {
  user: User | null;
  refreshUser: () => Promise<void>;
  avatarUrl: string;
}

const UserContext = createContext<UserContextType | undefined>(undefined);

export function UserProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [refreshFailed, setRefreshFailed] = useState(false);
  const router = useRouter();
  const pathname = usePathname();
  const revision = useRef(0);

  const getAvatarUrl = useCallback((u: User | null) => {
    if (!u) return "";
    const style = u.user_metadata?.avatar_style || "shapes";
    return `https://api.dicebear.com/9.x/${style}/svg?seed=${u.id}&backgroundColor=09090b`;
  }, []);

  const refreshUser = useCallback(async () => {
    const request = ++revision.current;
    setRefreshFailed(false);
    const {
      data: { user },
      error,
    } = await supabase.auth.getUser().catch(() => ({
      data: { user: null }, error: { status: 0 },
    }));
    if (request !== revision.current) return;
    if (!user) {
      if (error && (!error.status || error.status >= 500)) {
        setRefreshFailed(true);
        return;
      }
      setUser(null);
      router.replace("/auth/signin");
      return;
    }

    if (!pathname?.startsWith("/auth/")) {
      const assurance = await supabase.auth.mfa.getAuthenticatorAssuranceLevel().catch(() => null);
      if (request !== revision.current) return;
      if (!assurance?.data?.currentLevel || !assurance.data.nextLevel || assurance.error) {
        setUser(null);
        setRefreshFailed(true);
        return;
      }
      // Enrollment can change after the cached session was issued.
      const enrolled = user.factors?.some((factor) => factor.status === "verified");
      if (assurance.data.currentLevel === "aal1" && (enrolled || assurance.data.nextLevel === "aal2")) {
        setUser(null);
        router.replace("/auth/signin?mfa_required=true");
        return;
      }
    }

    setUser(user);
  }, [pathname, router]);

  useEffect(() => {
    void refreshUser();
    let timer: ReturnType<typeof setTimeout> | undefined;

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((event, session) => {
      if (event === "INITIAL_SESSION") return;
      ++revision.current;
      clearTimeout(timer);
      if (!session) {
        setUser(null);
        router.replace("/");
        return;
      }
      setUser((current) => current?.id === session.user.id ? current : null);
      // Wait for Supabase to release the auth event lock before reading the new session.
      timer = setTimeout(() => void refreshUser(), 0);
    });

    return () => {
      ++revision.current;
      clearTimeout(timer);
      subscription.unsubscribe();
    };
  }, [refreshUser]);

  return (
    <UserContext.Provider
      value={{ user, refreshUser, avatarUrl: getAvatarUrl(user) }}
    >
      {user && <React.Fragment key={user.id}>{children}</React.Fragment>}
      {!user && refreshFailed && (
        <div className="min-h-screen flex flex-col items-center justify-center gap-4">
          <p>Could not load your session.</p>
          <button className="text-emerald-400" onClick={() => void refreshUser()}>Try again</button>
        </div>
      )}
    </UserContext.Provider>
  );
}

export const useUser = () => {
  const context = useContext(UserContext);
  if (!context) throw new Error("useUser must be used within a UserProvider");
  return context;
};
