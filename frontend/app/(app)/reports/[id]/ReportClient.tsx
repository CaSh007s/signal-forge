"use client";

import { useState, useEffect, useEffectEvent, useRef } from "react";
import { useParams, useRouter } from "next/navigation";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  Copy,
  Check,
  Download,
  TrendingUp,
  Loader2,
  ArrowLeft,
  RefreshCw,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { getToken } from "@/lib/auth";
import { useWorkspaceEvents } from "@/lib/workspace-events";
import { useUser } from "@/context/user-context";
import { StockChart } from "@/components/stock-chart";
import type { jsPDF } from "jspdf";

interface ChartData {
  symbol: string;
  currency: string;
  history: { date: string; price: number }[];
}

interface ReportState {
  title: string;
  content: string;
  chartData?: ChartData;
  sentiment_score?: number;
}

export default function ReportClient() {
  const params = useParams();
  const router = useRouter();
  const reportId = params.id as string;
  const { user } = useUser();
  const currency = user?.user_metadata?.global_currency;
  const [reload, setReload] = useState(0);
  const actions = useRef<AbortController | null>(null);
  const notify = useWorkspaceEvents((change) => {
    if (change.kind === "purge" || (change.kind === "report" && String(change.id) === reportId)) {
      setReload((value) => value + 1);
    }
  });

  const [loading, setLoading] = useState(true);
  const [report, setReport] = useState<ReportState | null>(null);
  const [copied, setCopied] = useState(false);
  const copyTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const [downloading, setDownloading] = useState(false);
  const [regenerating, setRegenerating] = useState(false);
  const [activeTimeframe, setActiveTimeframe] = useState("3M");
  const [chartLoading, setChartLoading] = useState(false);
  const [chartError, setChartError] = useState(false);
  const [reportError, setReportError] = useState("");

  const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

  useEffect(() => {
    const controller = new AbortController();
    actions.current = controller;
    setDownloading(false);
    setCopied(false);
    setChartLoading(false);
    setRegenerating(false);

    const fetchReport = async () => {
      setLoading(true);
      setReportError("");
      setReport(null);
      setActiveTimeframe("3M");
      setChartError(false);
      try {
        const token = await getToken();
        if (controller.signal.aborted) return;
        if (!token) {
          router.replace("/auth/signin");
          return;
        }
        const response = await fetch(`${API_URL}/api/reports/${reportId}`, {
          headers: { Authorization: `Bearer ${token}` },
          signal: controller.signal,
        });
        if (controller.signal.aborted) return;
        if (response.status === 401) {
          router.replace("/auth/signin");
          return;
        }
        if (response.status === 404) {
          setReportError("Report not found.");
          return;
        }
        if (!response.ok) throw new Error("Report request failed");
        const data = await response.json();
        if (!controller.signal.aborted) {
          setReport({
            title: data.company_name,
            content: data.report_content,
            chartData: data.chart_data || undefined,
            sentiment_score: data.sentiment_score ?? undefined,
          });
        }
      } catch {
        if (!controller.signal.aborted) setReportError("Could not load this report. Please try again.");
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    };

    void fetchReport();
    return () => {
      controller.abort();
      clearTimeout(copyTimer.current);
    };
  }, [API_URL, reportId, router, currency, reload]);

  const copyToClipboard = async () => {
    if (!report) return;
    const signal = actions.current?.signal;
    try {
      await navigator.clipboard.writeText(report.content);
      if (signal?.aborted) return;
      clearTimeout(copyTimer.current);
      setCopied(true);
      copyTimer.current = setTimeout(() => setCopied(false), 2000);
    } catch {
      if (!signal?.aborted) alert("Could not copy the report. Please try again.");
    }
  };

  const regenerateReport = async () => {
    if (!report || chartLoading || regenerating) return;
    const signal = actions.current?.signal;
    setRegenerating(true);

    try {
      const token = await getToken();
      if (signal?.aborted) return;
      if (!token) {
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
        body: JSON.stringify({ query: report.title, force_regenerate: true }),
      });

      if (signal?.aborted) return;
      if (res.status === 401) {
        router.replace("/auth/signin");
        return;
      }
      if (res.status === 409) {
        alert("Analysis superseded. Refreshing the report.");
        setReload((value) => value + 1);
        return;
      }
      if (res.status === 428) {
        alert(
          "API Key invalid or exhausted. Please return to the Agent page to provide a new key.",
        );
        router.push("/agent?byok=required");
        return;
      }

      if (res.status === 429) {
        alert(
          "Gemini usage limit reached. Please try again later.",
        );
        return;
      }

      if (res.ok) {
        const data = await res.json();
        if (signal?.aborted) return;
        notify({ kind: "report", id: data.id });
        setReport({
          title: data.company_name,
          content: data.report_content,
          chartData: data.chart_data || undefined,
          sentiment_score: data.sentiment_score ?? undefined,
        });
        setActiveTimeframe("3M");
        setChartError(false);
      } else {
        alert("Failed to regenerate report. Please try again.");
      }
    } catch (error) {
      if (signal?.aborted) return;
      console.error(error);
      alert("Network error regenerating report.");
    } finally {
      if (!signal?.aborted) setRegenerating(false);
    }
  };

  const handleTimeframeChange = async (tf: string) => {
    if (!report || chartLoading || regenerating || activeTimeframe === tf || !reportId) return;
    const signal = actions.current?.signal;
    setChartLoading(true);
    setChartError(false);

    try {
      const token = await getToken();
      if (signal?.aborted) return;
      if (!token) {
        router.replace("/auth/signin");
        return;
      }
      const response = await fetch(
        `${API_URL}/api/reports/${reportId}/chart?timeframe=${tf}`,
        { headers: { Authorization: `Bearer ${token}` }, signal },
      );
      if (response.status === 401) {
        router.replace("/auth/signin");
        return;
      }
      if (!response.ok) throw new Error("Timeframe request failed");
      const chartData: ChartData = await response.json();
      if (signal?.aborted) return;
      if (!chartData.history?.length) throw new Error("No chart data");
      setReport((current) => current ? { ...current, chartData } : current);
      setActiveTimeframe(tf);
    } catch {
      if (!signal?.aborted) setChartError(true);
    } finally {
      if (!signal?.aborted) setChartLoading(false);
    }
  };

  // --- PDF GENERATOR ---
  const downloadPDF = useEffectEvent(async (signal: AbortSignal) => {
    try {
      const [{ toPng }, { jsPDF }] = await Promise.all([
        import("html-to-image"),
        import("jspdf"),
        document.fonts.ready,
      ]);
      if (signal.aborted || !report) return;
      const element = document.getElementById("print-content");
      if (!element) throw new Error("Print view unavailable");

      const dataUrl = await toPng(element, {
        quality: 1.0,
        pixelRatio: 2,
        backgroundColor: "#ffffff",
      });
      if (signal.aborted) return;

      const pdf = new jsPDF("p", "mm", "a4");
      const pageWidth = pdf.internal.pageSize.getWidth();
      const pageHeight = pdf.internal.pageSize.getHeight();
      const imgProps = pdf.getImageProperties(dataUrl);
      const imgHeight = (imgProps.height * pageWidth) / imgProps.width;

      const TOP_MARGIN = 20;
      const BOTTOM_MARGIN = 25;
      const USABLE_HEIGHT = pageHeight - TOP_MARGIN - BOTTOM_MARGIN;

      let heightLeft = imgHeight;
      let position = 0;
      let page = 1;

      // --- PAGE 1 ---
      pdf.addImage(
        dataUrl,
        "PNG",
        0,
        position + TOP_MARGIN,
        pageWidth,
        imgHeight,
      );
      addFooter(pdf, page);

      heightLeft -= USABLE_HEIGHT;
      position -= USABLE_HEIGHT;

      // --- SUBSEQUENT PAGES ---
      while (heightLeft > 0) {
        page++;
        pdf.addPage();
        pdf.addImage(
          dataUrl,
          "PNG",
          0,
          position + TOP_MARGIN,
          pageWidth,
          imgHeight,
        );
        pdf.setFillColor(255, 255, 255);
        pdf.rect(0, 0, pageWidth, TOP_MARGIN, "F");

        addFooter(pdf, page);

        heightLeft -= USABLE_HEIGHT;
        position -= USABLE_HEIGHT;
      }

      pdf.save(`SignalForge_Brief_${report.title}.pdf`);
    } catch (error) {
      if (signal.aborted) return;
      console.error("PDF Error:", error);
      alert("PDF Generation failed.");
    } finally {
      if (!signal.aborted) setDownloading(false);
    }
  });

  useEffect(() => {
    if (!downloading || !report) return;
    const controller = new AbortController();
    const timer = setTimeout(() => void downloadPDF(controller.signal), 1500);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [downloading, report]);

  const addFooter = (pdf: jsPDF, pageNum: number) => {
    pdf.setFillColor(255, 255, 255);
    pdf.rect(0, 275, 210, 22, "F");

    pdf.setFont("helvetica", "normal");
    pdf.setFontSize(8);
    pdf.setTextColor(107, 114, 128);

    pdf.setDrawColor(229, 231, 235);
    pdf.line(15, 280, 195, 280);

    pdf.text("SignalForge Intelligence • Confidential Research", 15, 288);
    pdf.text(`Page ${pageNum}`, 195, 288, { align: "right" });
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] space-y-4">
        <Loader2 className="h-8 w-8 text-emerald-500 animate-spin" />
        <p className="text-zinc-400">Loading Intelligence Report...</p>
      </div>
    );
  }

  if (!report) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] space-y-4">
        <p role="alert" className="text-zinc-400">{reportError || "Report unavailable."}</p>
        <Button onClick={() => router.push("/dashboard")} variant="outline">
          Return to Dashboard
        </Button>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto space-y-8 pb-20">
      <div className="animate-slide-up space-y-6">
        {/* BACK NAVIGATION */}
        <Button
          variant="ghost"
          size="sm"
          onClick={() => router.push("/agent")}
          className="text-zinc-400 hover:text-white -ml-2 mb-2"
        >
          <ArrowLeft className="h-4 w-4 mr-2" />
          Back to Agent
        </Button>

        {/* HEADER */}
        <div className="lg:sticky lg:top-16 z-10 bg-zinc-950/80 backdrop-blur-md border-b border-zinc-800 py-4 -mx-4 px-4 md:-mx-8 md:px-8 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 bg-emerald-500/10 rounded-lg flex items-center justify-center border border-emerald-500/20">
              <TrendingUp className="h-5 w-5 text-emerald-500" />
            </div>
            <div>
              <h2 className="text-xl font-bold text-white leading-none">
                {report.title}
              </h2>
              <p className="text-xs text-zinc-400 font-mono mt-1">
                GENERATED REPORT
              </p>
            </div>
          </div>

          <div className="flex flex-wrap gap-2 items-center">
            {report.sentiment_score !== undefined && (
              <div
                className={`text-xs font-mono mr-2 px-3 py-1.5 rounded-lg border ${
                  report.sentiment_score > 60
                    ? "text-emerald-400 border-emerald-500/20 bg-emerald-500/10"
                    : report.sentiment_score < 40
                      ? "text-red-400 border-red-500/20 bg-red-500/10"
                      : "text-yellow-400 border-yellow-500/20 bg-yellow-500/10"
                }`}
              >
                SENTIMENT: {report.sentiment_score}/100
              </div>
            )}
            <Button
              variant="outline"
              size="sm"
              className="bg-zinc-900 border-zinc-700 text-zinc-300 hover:text-white"
              onClick={regenerateReport}
              disabled={regenerating || downloading || chartLoading}
            >
              <RefreshCw
                className={`h-4 w-4 mr-2 ${regenerating ? "animate-spin text-emerald-500" : ""}`}
              />
              {regenerating ? "Analyzing..." : "Regenerate Data"}
            </Button>
            <Button
              variant="outline"
              size="sm"
              className="bg-zinc-900 border-zinc-700 text-zinc-300 hover:text-white"
              onClick={copyToClipboard}
              disabled={regenerating}
            >
              {copied ? (
                <Check className="h-4 w-4 mr-2 text-emerald-500" />
              ) : (
                <Copy className="h-4 w-4 mr-2" />
              )}
              {copied ? "Copied" : "Copy"}
            </Button>
            <Button
              variant="outline"
              size="sm"
              className="bg-emerald-500 text-black hover:bg-emerald-400 font-medium"
              onClick={() => setDownloading(true)}
              disabled={downloading}
            >
              {downloading ? (
                <Loader2 className="h-4 w-4 mr-2 animate-spin" />
              ) : (
                <Download className="h-4 w-4 mr-2" />
              )}
              Download Report
            </Button>
          </div>
        </div>

        {/* STEALTH RENDER FOR PDF */}
        {downloading && <div aria-hidden="true" inert className="overflow-hidden h-0 w-0">
          <div
            id="print-content"
            style={{
              position: "relative",
              width: "794px",
              minHeight: "1123px",
              padding: "40px 60px",
              backgroundColor: "white",
              color: "black",
              fontFamily: "serif",
            }}
          >
            <style
              dangerouslySetInnerHTML={{
                __html: `
              @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;600&family=IBM+Plex+Serif:wght@400;600&display=swap');
              
              #print-content svg path, 
              #print-content svg line,
              #print-content svg rect {
                stroke: #374151 !important;
              }
              #print-content svg text {
                fill: #111827 !important;
              }
            `,
              }}
            />
            <div className="mb-8 border-b border-gray-300 pb-6">
              <div className="flex justify-between items-end mb-2">
                <h1
                  style={{
                    fontFamily: "'IBM Plex Sans', sans-serif",
                    fontSize: "24pt",
                    fontWeight: "600",
                    color: "#111827",
                    lineHeight: "1",
                  }}
                >
                  {report.title}
                </h1>
                <span
                  style={{
                    fontFamily: "'IBM Plex Serif', serif",
                    fontSize: "12pt",
                    color: "#6B7280",
                    fontStyle: "italic",
                  }}
                >
                  Investment Memorandum
                </span>
              </div>
              <div className="flex justify-between text-xs font-sans text-gray-500 uppercase tracking-widest">
                <span>SignalForge Intelligence</span>
                <span>{new Date().toLocaleDateString()}</span>
              </div>
            </div>

            {report.chartData && report.chartData.history && (
              <div
                className="w-full border border-gray-200"
                style={{ height: "300px", marginBottom: "80px" }}
              >
                <StockChart
                  forPrint
                  data={report.chartData.history}
                  currency={report.chartData.currency}
                  timeframe={activeTimeframe}
                />
              </div>
            )}

            <div className="prose max-w-none">
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                components={{
                  h1: ({ ...props }) => (
                    <h1
                      style={{
                        fontFamily: "'IBM Plex Sans', sans-serif",
                        fontSize: "16pt",
                        fontWeight: "600",
                        color: "#111827",
                        marginTop: "24px",
                        marginBottom: "12px",
                        borderBottom: "1px solid #E5E7EB",
                        paddingBottom: "4px",
                      }}
                      {...props}
                    />
                  ),
                  h2: ({ ...props }) => (
                    <h2
                      style={{
                        fontFamily: "'IBM Plex Sans', sans-serif",
                        fontSize: "14pt",
                        fontWeight: "600",
                        color: "#1F2937",
                        marginTop: "20px",
                        marginBottom: "10px",
                      }}
                      {...props}
                    />
                  ),
                  p: ({ ...props }) => (
                    <p
                      style={{
                        fontFamily: "'IBM Plex Serif', serif",
                        fontSize: "11pt",
                        lineHeight: "1.6",
                        color: "#374151",
                        marginBottom: "12px",
                        textAlign: "justify",
                      }}
                      {...props}
                    />
                  ),
                  li: ({ ...props }) => (
                    <li
                      style={{
                        fontFamily: "'IBM Plex Serif', serif",
                        fontSize: "11pt",
                        marginBottom: "4px",
                        color: "#374151",
                      }}
                      {...props}
                    />
                  ),
                  strong: ({ ...props }) => (
                    <strong
                      style={{ color: "#111827", fontWeight: "600" }}
                      {...props}
                    />
                  ),
                }}
              >
                {report.content}
              </ReactMarkdown>
            </div>
          </div>
        </div>}

        {/* VISIBLE UI */}
        <div
          className={`bg-bg p-0 sm:p-4 rounded-xl transition-opacity duration-300 ${regenerating ? "opacity-50 pointer-events-none" : "opacity-100"}`}
        >
          {report.chartData && report.chartData.history && (
            <div className="mt-6 mb-8 p-2 sm:p-4 bg-zinc-900/50 rounded-lg border border-zinc-800">
              <StockChart
                data={report.chartData.history}
                currency={report.chartData.currency}
                timeframe={activeTimeframe}
                onTimeframeChange={handleTimeframeChange}
                isLoading={chartLoading || regenerating}
              />
              {chartError && (
                <p role="alert" className="text-sm text-red-400">
                  Could not load that timeframe. The previous chart is still displayed.
                </p>
              )}
            </div>
          )}
          <div className="prose prose-invert prose-emerald max-w-none">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {report.content}
            </ReactMarkdown>
          </div>
        </div>
      </div>
    </div>
  );
}
