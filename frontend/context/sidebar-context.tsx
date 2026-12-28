"use client";

import React, { createContext, useContext, useState, useEffect } from "react";

interface SidebarContextType {
  isPinned: boolean;
  canPin: boolean;
  isHovered: boolean;
  setHovered: (hover: boolean) => void;
  togglePin: () => void;
  isExpanded: boolean;
}

const SidebarContext = createContext<SidebarContextType | undefined>(undefined);

export function SidebarProvider({ children }: { children: React.ReactNode }) {
  const [pinPreference, setPinPreference] = useState(false);
  const [canPin, setCanPin] = useState(false);
  const [isHovered, setHovered] = useState(false);

  useEffect(() => {
    const media = window.matchMedia("(min-width: 64rem) and (hover: hover)");
    const syncViewport = () => {
      setCanPin(media.matches);
      setHovered(false);
    };
    const syncPreference = (event: StorageEvent) => {
      if (event.key === "sidebar-pinned" || event.key === null) {
        setPinPreference(event.newValue === "true");
      }
    };
    try {
      setPinPreference(localStorage.getItem("sidebar-pinned") === "true");
    } catch {
      console.warn("Sidebar preference unavailable.");
    }
    syncViewport();
    window.addEventListener("storage", syncPreference);
    media.addEventListener("change", syncViewport);
    return () => {
      window.removeEventListener("storage", syncPreference);
      media.removeEventListener("change", syncViewport);
    };
  }, []);

  const togglePin = () => {
    const next = !pinPreference;
    setPinPreference(next);
    try {
      localStorage.setItem("sidebar-pinned", String(next));
    } catch {
      console.warn("Sidebar preference applies to this tab only.");
    }
  };

  const isPinned = canPin && pinPreference;
  const isExpanded = isPinned || isHovered;

  return (
    <SidebarContext.Provider
      value={{ isPinned, canPin, isHovered, setHovered, togglePin, isExpanded }}
    >
      {children}
    </SidebarContext.Provider>
  );
}

export const useSidebar = () => {
  const context = useContext(SidebarContext);
  if (!context)
    throw new Error("useSidebar must be used within a SidebarProvider");
  return context;
};
