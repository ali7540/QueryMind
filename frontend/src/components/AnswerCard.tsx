"use client";

import { Bookmark, Download } from "lucide-react";
import { useState } from "react";

import { ResultChart } from "@/components/ResultChart";
import { ResultTable } from "@/components/ResultTable";
import { SqlPanel } from "@/components/SqlPanel";
import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { ERROR_MESSAGES, getErrorMessage } from "@/lib/errors";
import type { AnswerMessage } from "@/lib/types";

interface AnswerCardProps {
  message: AnswerMessage;
  datasourceId: string;
  conversationId?: string;
  onRerunResult?: (answer: AnswerMessage) => void;
}

export function AnswerCard({
  message,
  datasourceId,
  conversationId,
  onRerunResult,
}: AnswerCardProps) {
  const { accessToken } = useAuth();
  const [saving, setSaving] = useState(false);
  const [saveOpen, setSaveOpen] = useState(false);
  const [saveTitle, setSaveTitle] = useState(message.question.slice(0, 60));
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  if (message.status === "error" && message.error) {
    const friendly = ERROR_MESSAGES[message.error.code] ?? message.error.message;
    return (
      <div className="rounded-lg border border-destructive/30 bg-destructive/10 p-4 space-y-2">
        <div className="text-sm font-medium text-destructive">{friendly}</div>
        {message.error.message && message.error.message !== friendly && (
          <div className="text-xs text-muted-foreground">{message.error.message}</div>
        )}
        {message.sql && (
          <SqlPanel
            initialSql={message.sql}
            datasourceId={datasourceId}
            conversationId={conversationId}
            onRerunResult={onRerunResult}
          />
        )}
      </div>
    );
  }

  const handleSave = async () => {
    if (!message.sql || !saveTitle.trim()) return;
    setSaving(true);
    setActionError(null);
    try {
      await apiFetch("/api/saved-queries", {
        method: "POST",
        body: JSON.stringify({
          title: saveTitle.trim(),
          question: message.question,
          sql: message.sql,
          datasource_id: datasourceId,
        }),
      });
      setSaveOpen(false);
      setSavedNotice("Saved");
    } catch (err) {
      setActionError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleDownloadCsv = async () => {
    if (!message.sql) return;
    setDownloading(true);
    setActionError(null);
    try {
      const res = await fetch("/api/query/download", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
        },
        credentials: "include",
        body: JSON.stringify({ datasource_id: datasourceId, sql: message.sql }),
      });
      if (!res.ok) {
        throw new Error(`Download failed (${res.status})`);
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "querymind-results.csv";
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setActionError(getErrorMessage(err));
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div className="rounded-lg border bg-card p-4 space-y-4">
      {message.explanation && (
        <p className="text-sm leading-relaxed text-foreground">{message.explanation}</p>
      )}

      {message.assumptions.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {message.assumptions.map((a, idx) => (
            <span
              key={idx}
              className="rounded-full bg-muted px-2.5 py-0.5 text-xs text-muted-foreground"
            >
              {a}
            </span>
          ))}
        </div>
      )}

      {message.chart_spec.type !== "table" && (
        <ResultChart
          chartSpec={message.chart_spec}
          columns={message.columns}
          rows={message.rows}
        />
      )}

      <ResultTable
        columns={message.columns}
        rows={message.rows}
        truncated={message.truncated}
      />

      {message.sql && (
        <SqlPanel
          initialSql={message.sql}
          datasourceId={datasourceId}
          conversationId={conversationId}
          onRerunResult={onRerunResult}
        />
      )}

      <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
        <div className="flex items-center gap-2">
          {message.sql && (
            <>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setSaveOpen((v) => !v)}
              >
                <Bookmark className="h-3.5 w-3.5 mr-1" />
                {savedNotice ?? "Save"}
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={handleDownloadCsv}
                disabled={downloading}
              >
                <Download className="h-3.5 w-3.5 mr-1" />
                {downloading ? "Downloading..." : "CSV"}
              </Button>
            </>
          )}
        </div>
        <span className="text-[11px] text-muted-foreground">
          {message.meta.provider} · {message.meta.model} · {message.meta.latency_ms} ms
        </span>
      </div>

      {saveOpen && (
        <div className="flex items-center gap-2 rounded-md border bg-muted/30 p-2">
          <input
            type="text"
            value={saveTitle}
            onChange={(e) => setSaveTitle(e.target.value)}
            placeholder="Title for saved query"
            className="flex-1 rounded-md border bg-background px-2.5 py-1 text-sm outline-none focus:ring-2 focus:ring-ring"
          />
          <Button size="sm" onClick={handleSave} disabled={saving || !saveTitle.trim()}>
            {saving ? "Saving..." : "Confirm"}
          </Button>
        </div>
      )}

      {actionError && <p className="text-xs text-destructive">{actionError}</p>}
    </div>
  );
}
