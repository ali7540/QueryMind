"use client";

import { ChevronDown, ChevronRight, Play, RotateCcw, Sparkles } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import type { AnswerMessage } from "@/lib/types";

interface SqlPanelProps {
  initialSql: string;
  datasourceId: string;
  conversationId?: string;
  onRerunResult?: (answer: AnswerMessage) => void;
}

export function SqlPanel({
  initialSql,
  datasourceId,
  conversationId,
  onRerunResult,
}: SqlPanelProps) {
  const [open, setOpen] = useState(false);
  const [sql, setSql] = useState(initialSql);
  const [running, setRunning] = useState(false);
  const [explaining, setExplaining] = useState(false);
  const [explanation, setExplanation] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleRun = async () => {
    setError(null);
    setRunning(true);
    try {
      const answer = await apiFetch<AnswerMessage>("/api/query/run", {
        method: "POST",
        body: JSON.stringify({
          datasource_id: datasourceId,
          sql,
          conversation_id: conversationId ?? null,
        }),
      });
      onRerunResult?.(answer);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setRunning(false);
    }
  };

  const handleExplain = async () => {
    setError(null);
    setExplaining(true);
    try {
      const res = await apiFetch<{ explanation: string }>("/api/query/explain", {
        method: "POST",
        body: JSON.stringify({ datasource_id: datasourceId, sql }),
      });
      setExplanation(res.explanation);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setExplaining(false);
    }
  };

  return (
    <div className="rounded-md border bg-muted/20">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        className="flex w-full items-center justify-between px-3 py-2 text-xs font-medium text-muted-foreground hover:text-foreground"
      >
        <span className="flex items-center gap-1.5">
          {open ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
          SQL Query
        </span>
        <span className="font-mono text-[11px] truncate max-w-md opacity-75">{sql}</span>
      </button>

      {open && (
        <div className="border-t p-3 space-y-2">
          <textarea
            value={sql}
            onChange={(e) => setSql(e.target.value)}
            rows={5}
            spellCheck={false}
            aria-label="Editable SQL query"
            className="w-full rounded-md border bg-background p-2.5 font-mono text-xs outline-none focus:ring-2 focus:ring-ring"
          />

          {error && (
            <div className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-1.5 text-xs text-destructive">
              {error}
            </div>
          )}

          {explanation && (
            <div className="rounded-md border bg-background px-3 py-2 text-xs text-foreground">
              <span className="font-medium">Explanation: </span>
              {explanation}
            </div>
          )}

          <div className="flex flex-wrap items-center gap-2">
            <Button size="sm" onClick={handleRun} disabled={running || !sql.trim()}>
              <Play className="h-3.5 w-3.5 mr-1" />
              {running ? "Running..." : "Run"}
            </Button>
            <Button
              size="sm"
              variant="outline"
              onClick={handleExplain}
              disabled={explaining || !sql.trim()}
            >
              <Sparkles className="h-3.5 w-3.5 mr-1" />
              {explaining ? "Explaining..." : "Explain"}
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => {
                setSql(initialSql);
                setError(null);
                setExplanation(null);
              }}
            >
              <RotateCcw className="h-3.5 w-3.5 mr-1" />
              Reset
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
