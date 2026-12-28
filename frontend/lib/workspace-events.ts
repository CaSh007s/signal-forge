"use client";

import { useEffect, useEffectEvent, useRef } from "react";
import { useUser } from "@/context/user-context";

type Change = { kind: "key" | "purge" } | { kind: "report"; id: number };

// Tabs exchange invalidations only. Each view reloads with its own session token.
export function useWorkspaceEvents(onChange: (change: Change) => void) {
  const { user } = useUser();
  const channel = useRef<BroadcastChannel | null>(null);
  const receive = useEffectEvent(onChange);

  useEffect(() => {
    if (!user || typeof BroadcastChannel === "undefined") return;
    const events = new BroadcastChannel(`workspace:${user.id}`);
    channel.current = events;
    events.onmessage = (event: MessageEvent<Change>) => receive(event.data);
    return () => {
      events.close();
      channel.current = null;
    };
  }, [user?.id]);

  return (change: Change) => channel.current?.postMessage(change);
}
