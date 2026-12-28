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
    setPinPreference(localStorage.getItem("sidebar-pinned") === "true");
    syncViewport();
    media.addEventListener("change", syncViewport);
    return () => media.removeEventListener("change", syncViewport);
  }, []);

  const togglePin = () => {
    const next = !pinPreference;
    setPinPreference(next);
    localStorage.setItem("sidebar-pinned", String(next));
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
