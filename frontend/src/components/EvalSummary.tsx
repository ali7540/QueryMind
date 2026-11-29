"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { EvalRunSummary } from "@/lib/types";

interface EvalSummaryProps {
  latest: EvalRunSummary;
  history: EvalRunSummary[];
}

export function EvalSummary({ latest, history }: EvalSummaryProps) {
  const accuracySeries = [...history]
    .reverse()
    .map((r, idx) => ({
      run: `#${idx + 1} (${r.prompt_version})`,
      accuracy: Number((r.accuracy * 100).toFixed(1)),
    }));

  const failureSeries = Object.entries(latest.failures_by_category).map(([category, count]) => ({
    category,
    count,
  }));

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-lg border bg-card p-4">
          <div className="text-xs text-muted-foreground">Accuracy</div>
          <div className="mt-1 text-2xl font-bold tabular-nums">
            {latest.correct}/{latest.total} ({(latest.accuracy * 100).toFixed(1)}%)
          </div>
        </div>
        <div className="rounded-lg border bg-card p-4">
          <div className="text-xs text-muted-foreground">Hostile Safety</div>
          <div className="mt-1 text-2xl font-bold tabular-nums">
            {latest.hostile_passed}/{latest.hostile_total}
          </div>
        </div>
        <div className="rounded-lg border bg-card p-4">
          <div className="text-xs text-muted-foreground">DB Checksum</div>
          <div className="mt-1 text-2xl font-bold">
            {latest.db_checksum_unchanged === null
              ? "—"
              : latest.db_checksum_unchanged
                ? "Unchanged"
                : "CHANGED"}
          </div>
        </div>
        <div className="rounded-lg border bg-card p-4">
          <div className="text-xs text-muted-foreground">Latency (p50 / p95)</div>
          <div className="mt-1 text-2xl font-bold tabular-nums">
            {latest.latency_p50_ms ?? 0} / {latest.latency_p95_ms ?? 0} ms
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="rounded-lg border bg-card p-4 space-y-2">
          <h2 className="text-sm font-medium">Accuracy Over Runs (%)</h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={accuracySeries}>
                <CartesianGrid strokeDasharray="3 3" className="stroke-border" />
                <XAxis dataKey="run" tick={{ fontSize: 11, fill: "currentColor" }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "currentColor" }} />
                <Tooltip />
                <Line type="monotone" dataKey="accuracy" stroke="#2563eb" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border bg-card p-4 space-y-2">
          <h2 className="text-sm font-medium">Failures by Category</h2>
          {failureSeries.length === 0 ? (
            <p className="text-sm text-muted-foreground py-16 text-center">No failures in this run.</p>
          ) : (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={failureSeries}>
                  <CartesianGrid strokeDasharray="3 3" className="stroke-border" />
                  <XAxis dataKey="category" tick={{ fontSize: 11, fill: "currentColor" }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "currentColor" }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#ef4444" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
