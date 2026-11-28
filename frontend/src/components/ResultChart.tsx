"use client";

import { useMemo } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { ChartSpec, ColumnMeta, JsonScalar } from "@/lib/types";

interface ResultChartProps {
  chartSpec: ChartSpec;
  columns: ColumnMeta[];
  rows: JsonScalar[][];
}

const CHART_COLORS = ["#2563eb", "#10b981", "#f59e0b", "#8b5cf6", "#ef4444", "#06b6d4"];

function truncateTick(value: unknown): string {
  const s = String(value ?? "");
  return s.length > 14 ? `${s.slice(0, 13)}…` : s;
}

export function ResultChart({ chartSpec, columns, rows }: ResultChartProps) {
  const records = useMemo(() => {
    return rows.map((row) => {
      const obj: Record<string, string | number | null> = {};
      columns.forEach((col, idx) => {
        const val = row[idx];
        obj[col.name] = typeof val === "boolean" ? String(val) : (val ?? null);
      });
      return obj;
    });
  }, [columns, rows]);

  if (chartSpec.type === "table" || rows.length === 0) {
    return null;
  }

  const yKeys = chartSpec.y && chartSpec.y.length > 0 ? chartSpec.y : [];
  const xKey = chartSpec.x ?? columns[0]?.name ?? "";

  if (chartSpec.type === "number") {
    const colName = yKeys[0] ?? columns[0]?.name ?? "Value";
    const val = records[0]?.[colName];
    const formatted =
      typeof val === "number" ? val.toLocaleString(undefined, { maximumFractionDigits: 2 }) : String(val ?? "—");
    return (
      <div className="rounded-lg border bg-muted/20 p-5">
        <div className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
          {chartSpec.title || colName}
        </div>
        <div className="mt-1 text-3xl font-bold tabular-nums">{formatted}</div>
      </div>
    );
  }

  if (chartSpec.type === "bar") {
    return (
      <div className="h-72 w-full rounded-lg border p-3">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={records} margin={{ top: 10, right: 16, left: 8, bottom: 36 }}>
            <CartesianGrid strokeDasharray="3 3" className="stroke-border" />
            <XAxis
              dataKey={xKey}
              tickFormatter={truncateTick}
              angle={-25}
              textAnchor="end"
              interval={0}
              height={55}
              tick={{ fontSize: 11, fill: "currentColor" }}
            />
            <YAxis tick={{ fontSize: 11, fill: "currentColor" }} />
            <Tooltip
              contentStyle={{
                backgroundColor: "var(--card)",
                borderColor: "var(--border)",
                color: "var(--foreground)",
              }}
            />
            {yKeys.length > 1 && <Legend />}
            {yKeys.map((yKey, idx) => (
              <Bar
                key={yKey}
                dataKey={yKey}
                fill={CHART_COLORS[idx % CHART_COLORS.length]}
                radius={[4, 4, 0, 0]}
              />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
    );
  }

  if (chartSpec.type === "line") {
    return (
      <div className="h-72 w-full rounded-lg border p-3">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={records} margin={{ top: 10, right: 16, left: 8, bottom: 24 }}>
            <CartesianGrid strokeDasharray="3 3" className="stroke-border" />
            <XAxis
              dataKey={xKey}
              tickFormatter={truncateTick}
              tick={{ fontSize: 11, fill: "currentColor" }}
            />
            <YAxis tick={{ fontSize: 11, fill: "currentColor" }} />
            <Tooltip
              contentStyle={{
                backgroundColor: "var(--card)",
                borderColor: "var(--border)",
                color: "var(--foreground)",
              }}
            />
            {yKeys.length > 1 && <Legend />}
            {yKeys.map((yKey, idx) => (
              <Line
                key={yKey}
                type="monotone"
                dataKey={yKey}
                stroke={CHART_COLORS[idx % CHART_COLORS.length]}
                strokeWidth={2}
                dot={{ r: 3 }}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    );
  }

  if (chartSpec.type === "pie" && yKeys[0]) {
    return (
      <div className="h-72 w-full rounded-lg border p-3">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Tooltip
              contentStyle={{
                backgroundColor: "var(--card)",
                borderColor: "var(--border)",
                color: "var(--foreground)",
              }}
            />
            <Legend />
            <Pie
              data={records}
              dataKey={yKeys[0]}
              nameKey={xKey}
              cx="50%"
              cy="50%"
              outerRadius={90}
              label={({ name }) => truncateTick(name)}
            >
              {records.map((_, idx) => (
                <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
              ))}
            </Pie>
          </PieChart>
        </ResponsiveContainer>
      </div>
    );
  }

  if (chartSpec.type === "scatter" && yKeys[0]) {
    return (
      <div className="h-72 w-full rounded-lg border p-3">
        <ResponsiveContainer width="100%" height="100%">
          <ScatterChart margin={{ top: 10, right: 16, left: 8, bottom: 16 }}>
            <CartesianGrid strokeDasharray="3 3" className="stroke-border" />
            <XAxis dataKey={xKey} name={xKey} tick={{ fontSize: 11, fill: "currentColor" }} />
            <YAxis dataKey={yKeys[0]} name={yKeys[0]} tick={{ fontSize: 11, fill: "currentColor" }} />
            <Tooltip
              cursor={{ strokeDasharray: "3 3" }}
              contentStyle={{
                backgroundColor: "var(--card)",
                borderColor: "var(--border)",
                color: "var(--foreground)",
              }}
            />
            <Scatter name={`${xKey} vs ${yKeys[0]}`} data={records} fill={CHART_COLORS[0]} />
          </ScatterChart>
        </ResponsiveContainer>
      </div>
    );
  }

  return null;
}
