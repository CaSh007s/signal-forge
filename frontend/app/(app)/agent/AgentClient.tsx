"use client";

import { useState, useEffect, useRef } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Terminal } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { API_URL, getToken } from "@/lib/auth";
import { ByokModal } from "@/components/ByokModal";
import { useWorkspaceEvents } from "@/lib/workspace-events";

export default function AgentPage() {
  const router = useRouter();

  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [logs, setLogs] = useState<
    { text: string; status: "pending" | "active" | "done" | "error" }[]
  >([]);

  const [showByok, setShowByok] = useState(false);
  const [hasCheckedByok, setHasCheckedByok] = useState(false);
  const [byokLoading, setByokLoading] = useState(false);

  const logsEndRef = useRef<HTMLDivElement>(null);
  const animationRef = useRef<NodeJS.Timeout | null>(null);
  const actions = useRef<AbortController | null>(null);
  const statusRequest = useRef<AbortController | null>(null);
  const invalidKey = useRef(false);
  const [revision, setRevision] = useState(0);
  const notify = useWorkspaceEvents((change) => {
    if (change.kind === "report") return;
    invalidKey.current = false;
    if (change.kind === "purge") setShowByok(true);
    setRevision((value) => value + 1);
  });

  useEffect(() => {
    logsEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs]);

  useEffect(() => {
    const controller = new AbortController();
    actions.current = controller;
    return () => {
      controller.abort();
      if (animationRef.current) clearTimeout(animationRef.current);
    };
  }, []);

  useEffect(() => {
    if (revision === 0 && new URLSearchParams(window.location.search).get("byok") === "required") {
      invalidKey.current = true;
      setShowByok(true);
      setHasCheckedByok(true);
    }
    const checkByokStatus = async () => {
      if (invalidKey.current || byokLoading) return;
      statusRequest.current?.abort();
      const controller = new AbortController();
      statusRequest.current = controller;
      const { signal } = controller;

      try {
        const token = await getToken();
        if (signal.aborted) return;
        if (!token) {
          router.replace("/auth/signin");
          return;
        }
        const res = await fetch(`${API_URL}/api/user/gemini-key/status`, {
          headers: { Authorization: `Bearer ${token}` },
          signal,
        });
        if (signal.aborted) return;
        if (res.status === 401) {
          router.replace("/auth/signin");
          return;
        }
        if (res.ok) {
          const data = await res.json();
          if (!signal.aborted) setShowByok(!data.hasKey);
        }
      } catch (err) {
        if (!signal.aborted) console.error("BYOK check failed", err);
      } finally {
        if (!signal.aborted) setHasCheckedByok(true);
      }
    };
    void checkByokStatus();
    window.addEventListener("focus", checkByokStatus);
    return () => {
      statusRequest.current?.abort();
      window.removeEventListener("focus", checkByokStatus);
    };
  }, [router, revision, byokLoading]);

  const startResearch = async () => {
    if (!input.trim() || loading) return;
    const signal = actions.current?.signal;
    setLoading(true);

    const initialSteps = [
      {
        text: "Initializing Market Intelligence Engine...",
        status: "done" as const,
      },
      {
        text: `Intercepting query: "${input.toUpperCase()}"`,
        status: "done" as const,
      },
      {
        text: "Resolving natural language query to official ticker symbol...",
        status: "active" as const,
      },
      {
        text: "Establishing secure connection to global market data feeds...",
        status: "pending" as const,
      },
      {
        text: "Analyzing 90-day historical price action and volume...",
        status: "pending" as const,
      },
      {
        text: "Scraping real-time market news and sentiment...",
        status: "pending" as const,
      },
      {
        text: "Synthesizing executive briefing via generative AI...",
        status: "pending" as const,
      },
      { text: "Finalizing report formatting...", status: "pending" as const },
    ];

    setLogs(initialSteps);

    // Simulate the steps progressing dynamically
    let currentStepIndex = 2;
    const progressLogs = () => {
      if (currentStepIndex >= initialSteps.length - 1) return;

      const previousStep = currentStepIndex++;
      const activeStep = currentStepIndex;
      setLogs((prev) => prev.map((log, index) => {
        if (index === previousStep) return { ...log, status: "done" };
        if (index === activeStep) return { ...log, status: "active" };
        return log;
      }));

      // Randomize the delay to make it feel like real asynchronous work
      const nextDelay = Math.floor(Math.random() * 1500) + 800;
      animationRef.current = setTimeout(progressLogs, nextDelay);
    };

    animationRef.current = setTimeout(progressLogs, 1200);

    try {
      const token = await getToken();
      if (signal?.aborted) return;
      if (!token) {
        if (animationRef.current) clearTimeout(animationRef.current);
        setLoading(false);
        router.replace("/auth/signin");
        return;
      }

      const res = await fetch(`${API_URL}/api/analyze`, {
        method: "POST",
        signal,
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ query: input }),
      });

      if (signal?.aborted) return;
      if (animationRef.current) clearTimeout(animationRef.current);

      if (res.status === 401) {
        setLoading(false);
        router.replace("/auth/signin");
        return;
      }

      if (res.status === 428) {
        statusRequest.current?.abort();
        invalidKey.current = true;
        setShowByok(true);
        setLogs((prev) => [
          ...prev,
          {
            text: "⚠️ Bring Your Own Key (BYOK) Required or Invalid.",
            status: "error" as const,
          },
        ]);
        setLoading(false);
        return;
      }

      if (res.status === 429) {
        setLogs((prev) => [
          ...prev,
          {
            text: "🛑 Gemini usage limit reached. Please try again later.",
            status: "error" as const,
          },
        ]);
        setLoading(false);
        return;
      }

      if (res.status === 400 || res.status === 409) {
        const errorData = await res.json();
        setLogs((prev) => {
          const next = [...prev];
          if (next[currentStepIndex]) next[currentStepIndex] = { ...next[currentStepIndex], status: "error" };
          return [
            ...next,
            {
              text: `❌ Error: ${errorData.detail || "Could not identify a publicly traded company."}`,
              status: "error" as const,
            },
          ];
        });
        setLoading(false);
        return;
      }

      if (res.ok) {
        const data = await res.json();
        if (signal?.aborted) return;
        notify({ kind: "report", id: data.id });
        setLogs((prev) => {
          const next = prev.map((l) =>
            l.status === "active" || l.status === "pending"
              ? { ...l, status: "done" as const }
              : l,
          );
          return [
            ...next,
            {
              text: "✨ Report Synthesized successfully! Redirecting...",
              status: "done" as const,
            },
          ];
        });

        // Redirect immediately to the new dedicated report page
        animationRef.current = setTimeout(() => {
          router.push(`/reports/${data.id}`);
        }, 800);
      } else {
        setLogs((prev) => [
          ...prev.map((l) =>
            l.status === "active" ? { ...l, status: "error" as const } : l,
          ),
          { text: "❌ Error: Analysis failed.", status: "error" as const },
        ]);
        setLoading(false);
      }
    } catch {
      if (signal?.aborted) return;
      if (animationRef.current) clearTimeout(animationRef.current);
      setLogs((prev) => [
        ...prev.map((l) =>
          l.status === "active" ? { ...l, status: "error" as const } : l,
        ),
        { text: "❌ Error: Connection failed.", status: "error" as const },
      ]);
      setLoading(false);
    }
  };

  const handleByokSubmit = async (key: string) => {
    const signal = actions.current?.signal;
    setByokLoading(true);
    try {
      const token = await getToken();
      if (signal?.aborted) return;
      if (!token) {
        router.replace("/auth/signin");
        return;
      }
      const res = await fetch(`${API_URL}/api/user/gemini-key`, {
        method: "POST",
        signal,
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ api_key: key }),
      });
      if (signal?.aborted) return;
      if (res.ok) {
        notify({ kind: "key" });
        invalidKey.current = false;
        setRevision((value) => value + 1);
        if (new URLSearchParams(window.location.search).get("byok") === "required") {
          router.replace("/agent");
        }
        setShowByok(false);
      } else {
        alert("Failed to save key. Please try again.");
      }
    } catch (error) {
      if (signal?.aborted) return;
      console.error(error);
      alert("Network error saving key.");
    } finally {
      setByokLoading(false);
    }
  };

  const requestError = logs.filter((log) => log.status === "error").at(-1)?.text;

  return (
    <div className="max-w-4xl mx-auto space-y-8 pb-20">
      {/* 1. INPUT AREA */}
      {!loading && (
        <div className="min-h-[60vh] flex flex-col items-center justify-center space-y-8 text-center animate-fade-in">
          <div className="space-y-4">
            <div className="h-16 w-16 mx-auto bg-zinc-800 rounded-2xl flex items-center justify-center border border-zinc-700 shadow-xl">
              <Terminal className="h-8 w-8 text-emerald-400" />
            </div>
            <h1 className="text-4xl font-bold tracking-tight text-white">
              Market Intelligence Agent
            </h1>
            <p className="text-zinc-400 max-w-lg mx-auto text-lg">
              Enter a stock ticker (e.g., AAPL, TSLA, NVDA). The agent will
              autonomously gather data, analyze sentiment, and generate a
              briefing.
            </p>
          </div>

          {hasCheckedByok && !showByok ? (
            <div className="flex w-full max-w-md flex-col items-stretch gap-2 sm:flex-row animate-slide-up">
              <Input
                placeholder="e.g. AAPL, TSLA..."
                aria-label="Company or ticker"
                className="h-14 text-lg bg-zinc-900 border-zinc-700 focus-visible:ring-emerald-500/50"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && startResearch()}
              />
              <Button
                size="lg"
                className="h-14 px-8 bg-emerald-500 hover:bg-emerald-600 text-black font-semibold text-lg"
                aria-label="Start analysis"
                onClick={startResearch}
              >
                <ArrowRight className="h-6 w-6" />
              </Button>
            </div>
          ) : (
            <div className="flex w-full max-w-md flex-col items-center justify-center p-6 bg-zinc-900/50 border border-zinc-800 rounded-xl space-y-3">
              <div className="h-10 w-10 bg-zinc-950 rounded-full flex items-center justify-center border border-zinc-800">
                <span className="text-zinc-500 text-xl">🔒</span>
              </div>
              <p className="text-zinc-400 font-medium">
                Authentication Required
              </p>
              <p className="text-sm text-zinc-500 text-center">
                Please provide your Gemini API Key in the popup to unlock the
                intelligence engine.
              </p>
            </div>
          )}
          {requestError && <p role="alert" className="text-sm text-red-400">{requestError}</p>}
        </div>
      )}

      {/* 2. LOADING STATE */}
      {loading && (
        <div className="max-w-2xl mx-auto mt-20">
          <div className="bg-zinc-950 rounded-lg border border-zinc-800 overflow-hidden shadow-2xl font-mono text-sm">
            <div className="bg-zinc-900 px-4 py-2 border-b border-zinc-800 flex items-center gap-2">
              <div className="flex gap-1.5">
                <div className="w-3 h-3 rounded-full bg-red-500/20 border border-red-500/50" />
                <div className="w-3 h-3 rounded-full bg-yellow-500/20 border border-yellow-500/50" />
                <div className="w-3 h-3 rounded-full bg-emerald-500/20 border border-emerald-500/50" />
              </div>
              <span className="text-zinc-500 ml-2">agent_process.exe</span>
            </div>
            <div className="p-6 space-y-3 h-64 overflow-y-auto">
              {logs
                .filter((l) => l.status !== "pending")
                .map((log, i) => (
                  <div
                    key={i}
                    className="flex gap-3 text-zinc-300 transition-all duration-300 ease-in-out"
                  >
                    <span className="text-zinc-600 select-none">{">"}</span>
                    <span
                      className={`min-w-0 flex-1 wrap-anywhere ${
                        log.status === "error"
                          ? "text-red-400 font-semibold"
                          : log.status === "active"
                            ? "text-emerald-400"
                            : "text-emerald-500/60"
                      }`}
                    >
                      {log.text}
                      {log.status === "active" && (
                        <span className="ml-0.5 inline-block w-2.5 h-4 bg-emerald-400 animate-pulse relative top-0.5" />
                      )}
                    </span>
                  </div>
                ))}
              <div ref={logsEndRef} />
            </div>
          </div>
        </div>
      )}

      {showByok && <ByokModal
        isOpen={showByok}
        loading={byokLoading}
        onSubmit={handleByokSubmit}
      />}
    </div>
  );
}
