"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { motion, AnimatePresence } from "framer-motion";
import { Search, Plus, TrendingUp, Clock, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { API_URL, getToken } from "@/lib/auth";
import { useWorkspaceEvents } from "@/lib/workspace-events";
import { useUser } from "@/context/user-context";

interface ChartData {
  symbol: string;
  currency: string;
  history: { date: string; price: number }[];
}

interface Report {
  id: number;
  company_name: string;
  created_at: string;
  report_content: string;
  chart_data?: ChartData;
  sentiment_score?: number;
}

interface APIReport {
  id: number;
  company_name: string;
  created_at: string;
  report_content: string;
  chart_data?: ChartData;
  sentiment_score?: number;
  owner_id: number;
}

export default function DashboardPage() {
  const router = useRouter();
  const [reports, setReports] = useState<Report[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(false);
  const [reload, setReload] = useState(0);
  const [deleteError, setDeleteError] = useState("");
  const [deletingIds, setDeletingIds] = useState<number[]>([]);
  const pendingList = useRef<AbortController | null>(null);
  const { user } = useUser();
  const currency = user?.user_metadata?.global_currency;
  const notify = useWorkspaceEvents((change) => {
    if (change.kind === "key") return;
    if (change.kind === "purge") setReports([]);
    setReload((value) => value + 1);
  });

  useEffect(() => {
    const controller = new AbortController();
    pendingList.current = controller;
    const fetchReports = async () => {
      setLoadError(false);
      try {
        const token = await getToken();
        if (controller.signal.aborted) return;
        if (!token) {
          router.replace("/auth/signin");
          return;
        }

        const response = await fetch(`${API_URL}/api/reports`, {
          headers: { Authorization: `Bearer ${token}` },
          signal: controller.signal,
        });
        if (controller.signal.aborted) return;
        if (response.status === 401) {
          router.replace("/auth/signin");
          return;
        }
        if (!response.ok) throw new Error("Archive request failed");
        const data: APIReport[] = await response.json();
        if (!controller.signal.aborted) {
          setReports(data.map((report) => ({
            ...report,
            sentiment_score: report.sentiment_score ?? 50,
          })));
        }
      } catch {
        if (!controller.signal.aborted) setLoadError(true);
      } finally {
        if (pendingList.current === controller) pendingList.current = null;
        if (!controller.signal.aborted) setLoading(false);
      }
    };

    void fetchReports();
    return () => {
      controller.abort();
      pendingList.current = null;
    };
  }, [router, reload, currency]);

  const handleDelete = async (e: React.MouseEvent, id: number) => {
    e.stopPropagation();
    if (deletingIds.includes(id) || !confirm("Purge this report from the archive?")) return;

    setDeleteError("");
    setDeletingIds((prev) => [...prev, id]);
    const sessionError = "Your session has expired. Sign in again to delete this report.";
    try {
      const token = await getToken();
      if (!token) {
        setDeleteError(sessionError);
        return;
      }
      const response = await fetch(`${API_URL}/api/reports/${id}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` },
      });
      if (response.status === 401) {
        setDeleteError(sessionError);
        return;
      }
      if (!response.ok) throw new Error("Delete request failed");
      // A background refresh may have read the archive before DELETE committed.
      if (pendingList.current) {
        pendingList.current.abort();
        setReload((value) => value + 1);
      }
      notify({ kind: "report", id });
      setReports((prev) => prev.filter((report) => report.id !== id));
    } catch {
      setDeleteError("Could not delete the report. Please try again.");
    } finally {
      setDeletingIds((prev) => prev.filter((reportId) => reportId !== id));
    }
  };

  const filteredReports = reports.filter((r) =>
    r.company_name.toLowerCase().includes(search.toLowerCase()),
  );

  return (
    <div className="max-w-7xl mx-auto space-y-12">
      {/* 1. HEADER */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-6">
        <div className="space-y-2">
          <motion.h1
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="text-3xl font-light text-white tracking-tight"
          >
            Intelligence Archive
          </motion.h1>
          <motion.p
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.1 }}
            className="text-zinc-500 font-light"
          >
            Private Vault // SignalForge V1
          </motion.p>
        </div>

        <motion.div
          initial={{ opacity: 0, x: 20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: 0.2 }}
          className="flex min-w-0 flex-wrap items-center gap-4"
        >
          <div className="relative group w-full sm:w-auto">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-zinc-600 group-focus-within:text-emerald-500 transition-colors" />
            <input
              type="text"
              placeholder="Filter ticker..."
              aria-label="Filter ticker"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="bg-zinc-900/50 border border-zinc-800 focus:border-emerald-500/50 rounded-full py-2 pl-10 pr-4 text-sm text-white placeholder:text-zinc-600 outline-none w-full sm:w-48 lg:focus:w-64 transition-all duration-500"
            />
          </div>

          <Button
            onClick={() => router.push("/agent")}
            className="bg-white text-black hover:bg-emerald-400 hover:text-black border-none rounded-full px-6 transition-all duration-300 shadow-[0_0_20px_rgba(255,255,255,0.1)] hover:shadow-[0_0_20px_rgba(52,211,153,0.4)]"
          >
            <Plus className="w-4 h-4 mr-2" /> New Analysis
          </Button>
        </motion.div>
      </div>

      {deleteError && <p role="alert" className="text-sm text-red-400">{deleteError}</p>}

      {/* 2. GRID */}
      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {[1, 2, 3].map((i) => (
            <div
              key={i}
              className="h-48 bg-zinc-900/30 rounded-2xl animate-pulse border border-white/5"
            />
          ))}
        </div>
      ) : loadError ? (
        <div className="space-y-3 text-sm">
          <p role="alert" className="text-red-400">Could not load your archive.</p>
          <Button variant="outline" onClick={() => {
            setLoadError(false);
            setLoading(true);
            setReload((value) => value + 1);
          }}>
            Try again
          </Button>
        </div>
      ) : filteredReports.length === 0 ? (
        <div className="h-96 flex flex-col items-center justify-center border border-dashed border-zinc-800 rounded-3xl bg-zinc-900/10">
          <div className="w-16 h-16 bg-zinc-900 rounded-full flex items-center justify-center mb-4">
            <TrendingUp className="w-6 h-6 text-zinc-600" />
          </div>
          <p className="text-zinc-500 font-light">{reports.length ? "No matching reports." : "Your archive is empty."}</p>
          <Button
            variant="link"
            onClick={() => router.push("/agent")}
            className="text-emerald-500 mt-2"
          >
            Go to Agent &rarr;
          </Button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          <AnimatePresence mode="popLayout">
            {filteredReports.map((report, i) => (
              <ReportCard
                key={report.id}
                report={report}
                index={i}
                deleting={deletingIds.includes(report.id)}
                onDelete={(e) => handleDelete(e, report.id)}
              />
            ))}
          </AnimatePresence>
        </div>
      )}
    </div>
  );
}

function ReportCard({
  report,
  index,
  deleting,
  onDelete,
}: {
  report: Report;
  index: number;
  deleting: boolean;
  onDelete: (e: React.MouseEvent) => void;
}) {
  const router = useRouter();
  const score = report.sentiment_score ?? 50;

  return (
    <motion.div
      layout
      initial={{ opacity: 0, scale: 0.9 }}
      animate={{ opacity: 1, scale: 1 }}
      exit={{ opacity: 0, scale: 0.9, transition: { duration: 0.2 } }}
      transition={{ delay: index * 0.05 }}
      whileHover={{ y: -5, boxShadow: "0 20px 40px -10px rgba(0,0,0,0.5)" }}
      onClick={() => router.push(`/reports/${report.id}`)}
      className="group relative h-52 bg-zinc-900/40 backdrop-blur-md border border-white/5 hover:border-emerald-500/30 rounded-2xl p-6 cursor-pointer overflow-hidden transition-colors duration-500"
    >
      <div className="absolute inset-0 bg-linear-to-br from-emerald-500/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-500" />

      <div className="relative z-10 flex flex-col h-full justify-between">
        <div className="flex justify-between items-start">
          <div>
            <h3 className="text-2xl font-bold text-white tracking-tight font-brand">
              {report.company_name}
            </h3>
            <p className="text-sm text-zinc-500">
              Report #{report.id.toString().padStart(4, "0")}
            </p>
          </div>

          <div className="flex items-end gap-1 h-8">
            {[40, 60, 45, 70, 50].map((h, j) => (
              <div
                key={j}
                style={{ height: `${h * (score / 100) + 20}%` }}
                className={`w-1 rounded-sm ${
                  score > 60
                    ? "bg-emerald-500/40"
                    : score < 40
                      ? "bg-red-500/40"
                      : "bg-yellow-500/40"
                }`}
              />
            ))}
          </div>
        </div>

        <div className="space-y-2">
          <div className="flex items-center gap-2 text-xs text-zinc-500 font-mono">
            <Clock className="w-3 h-3" />
            <span>{new Date(report.created_at).toLocaleDateString()}</span>
          </div>
          <div className="flex justify-between items-end">
            <div
              className={`text-xs font-mono inline-block px-2 py-1 rounded border ${
                score > 60
                  ? "text-emerald-400 border-emerald-500/20 bg-emerald-500/10"
                  : score < 40
                    ? "text-red-400 border-red-500/20 bg-red-500/10"
                    : "text-yellow-400 border-yellow-500/20 bg-yellow-500/10"
              }`}
            >
              SENTIMENT: {score}/100
            </div>

            <button
              onClick={onDelete}
              disabled={deleting}
              aria-label={`Delete ${report.company_name} report`}
              className="[@media(hover:hover)]:opacity-0 group-hover:opacity-100 focus-visible:opacity-100 disabled:cursor-wait p-2 hover:bg-red-500/20 hover:text-red-400 text-zinc-600 rounded-lg transition-all duration-200"
              title="Delete Report"
            >
              <Trash2 className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>
    </motion.div>
  );
}
