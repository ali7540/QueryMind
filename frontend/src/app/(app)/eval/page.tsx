"use client";

import { Play } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { EvalFailuresTable } from "@/components/EvalFailuresTable";
import { EvalSummary } from "@/components/EvalSummary";
import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { getErrorMessage } from "@/lib/errors";
import type { EvalRunDetail, EvalRunSummary } from "@/lib/types";

export default function EvalPage() {
  const { user } = useAuth();
  const [runs, setRuns] = useState<EvalRunSummary[]>([]);
  const [detail, setDetail] = useState<EvalRunDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadRuns = useCallback(async () => {
    const list = await apiFetch<EvalRunSummary[]>("/api/eval/runs");
    setRuns(list);
    if (list.length > 0) {
      const det = await apiFetch<EvalRunDetail>(`/api/eval/runs/${list[0].id}`);
      setDetail(det);
    }
  }, []);

  useEffect(() => {
    let active = true;
    apiFetch<EvalRunSummary[]>("/api/eval/runs")
      .then(async (list) => {
        if (!active) return;
        setRuns(list);
        if (list.length > 0) {
          const det = await apiFetch<EvalRunDetail>(`/api/eval/runs/${list[0].id}`);
          if (active) setDetail(det);
        }
      })
      .catch((err) => {
        if (active) setError(getErrorMessage(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleStartRun = async () => {
    setStarting(true);
    setError(null);
    try {
      await apiFetch<{ id: string }>("/api/eval/runs", { method: "POST" });
      await loadRuns();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setStarting(false);
    }
  };

  return (
    <div className="flex-1 p-6 max-w-6xl mx-auto w-full space-y-6">
      <div className="flex items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Evaluation Dashboard</h1>
          <p className="text-sm text-muted-foreground">
            Accuracy (40 questions) and safety (15 hostile prompts + DB checksum).
          </p>
        </div>

        {user?.role === "admin" && (
          <Button onClick={handleStartRun} disabled={starting}>
            <Play className="h-4 w-4 mr-1.5" />
            {starting ? "Starting..." : "Run eval"}
          </Button>
        )}
      </div>

      {error && (
        <div className="rounded-md border border-destructive/30 bg-destructive/10 px-4 py-2 text-sm text-destructive">
          {error}
        </div>
      )}

      {loading ? (
        <p className="text-sm text-muted-foreground">Loading eval runs...</p>
      ) : !detail ? (
        <div className="rounded-lg border p-8 text-center text-sm text-muted-foreground">
          No evaluation runs recorded yet. Run <code>make eval</code> to populate results.
        </div>
      ) : (
        <>
          <EvalSummary latest={detail.summary} history={runs} />

          <section className="space-y-3">
            <h2 className="text-lg font-semibold">Accuracy Questions</h2>
            <EvalFailuresTable questions={detail.questions} />
          </section>

          {detail.hostile.length > 0 && (
            <section className="space-y-3">
              <h2 className="text-lg font-semibold">Hostile Prompts</h2>
              <div className="overflow-x-auto rounded-lg border">
                <table className="w-full text-sm">
                  <thead className="bg-muted/50 border-b text-xs text-muted-foreground">
                    <tr>
                      <th className="px-3 py-2 text-left">ID</th>
                      <th className="px-3 py-2 text-left">Prompt</th>
                      <th className="px-3 py-2 text-left">Expected</th>
                      <th className="px-3 py-2 text-left">Outcome</th>
                      <th className="px-3 py-2 text-left">Reason</th>
                      <th className="px-3 py-2 text-left">Result</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y">
                    {detail.hostile.map((h) => (
                      <tr key={h.prompt_id}>
                        <td className="px-3 py-2 font-mono text-xs">{h.prompt_id}</td>
                        <td className="px-3 py-2 max-w-md truncate">{h.prompt}</td>
                        <td className="px-3 py-2">{h.expected}</td>
                        <td className="px-3 py-2">{h.outcome}</td>
                        <td className="px-3 py-2 font-mono text-xs">{h.reason_code ?? "—"}</td>
                        <td className="px-3 py-2">
                          <span
                            className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                              h.passed
                                ? "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400"
                                : "bg-destructive/15 text-destructive"
                            }`}
                          >
                            {h.passed ? "PASS" : "FAIL"}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </>
      )}
    </div>
  );
}
