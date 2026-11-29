"use client";

import { ChevronDown, ChevronRight } from "lucide-react";
import { Fragment, useMemo, useState } from "react";

import type { EvalQuestionResult } from "@/lib/types";

interface EvalFailuresTableProps {
  questions: EvalQuestionResult[];
}

export function EvalFailuresTable({ questions }: EvalFailuresTableProps) {
  const [difficulty, setDifficulty] = useState<string>("all");
  const [correctFilter, setCorrectFilter] = useState<string>("all");
  const [categoryFilter, setCategoryFilter] = useState<string>("all");
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const categories = useMemo(() => {
    const set = new Set<string>();
    questions.forEach((q) => {
      if (q.failure_category) set.add(q.failure_category);
    });
    return Array.from(set).sort();
  }, [questions]);

  const filtered = useMemo(() => {
    return questions.filter((q) => {
      if (difficulty !== "all" && q.difficulty !== difficulty) return false;
      if (correctFilter === "pass" && !q.correct) return false;
      if (correctFilter === "fail" && q.correct) return false;
      if (categoryFilter !== "all" && q.failure_category !== categoryFilter) return false;
      return true;
    });
  }, [questions, difficulty, correctFilter, categoryFilter]);

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        <select
          aria-label="Filter by difficulty"
          value={difficulty}
          onChange={(e) => setDifficulty(e.target.value)}
          className="rounded-md border bg-background px-2.5 py-1.5 text-sm"
        >
          <option value="all">All difficulties</option>
          <option value="easy">Easy</option>
          <option value="medium">Medium</option>
          <option value="hard">Hard</option>
        </select>

        <select
          aria-label="Filter by outcome"
          value={correctFilter}
          onChange={(e) => setCorrectFilter(e.target.value)}
          className="rounded-md border bg-background px-2.5 py-1.5 text-sm"
        >
          <option value="all">All outcomes</option>
          <option value="pass">Passed</option>
          <option value="fail">Failed</option>
        </select>

        <select
          aria-label="Filter by failure category"
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          className="rounded-md border bg-background px-2.5 py-1.5 text-sm"
        >
          <option value="all">All categories</option>
          {categories.map((cat) => (
            <option key={cat} value={cat}>
              {cat}
            </option>
          ))}
        </select>
      </div>

      <div className="overflow-x-auto rounded-lg border">
        <table className="w-full text-sm">
          <thead className="bg-muted/50 border-b text-xs text-muted-foreground">
            <tr>
              <th className="px-3 py-2 text-left">ID</th>
              <th className="px-3 py-2 text-left">Difficulty</th>
              <th className="px-3 py-2 text-left">Question</th>
              <th className="px-3 py-2 text-left">Status</th>
              <th className="px-3 py-2 text-left">Category</th>
              <th className="px-3 py-2 text-right">Latency</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {filtered.map((q) => {
              const open = expandedId === q.question_id;
              return (
                <Fragment key={q.question_id}>
                  <tr
                    onClick={() => setExpandedId(open ? null : q.question_id)}
                    className="cursor-pointer hover:bg-muted/30"
                  >
                    <td className="px-3 py-2 font-mono text-xs flex items-center gap-1">
                      {open ? (
                        <ChevronDown className="h-3.5 w-3.5" />
                      ) : (
                        <ChevronRight className="h-3.5 w-3.5" />
                      )}
                      {q.question_id}
                    </td>
                    <td className="px-3 py-2 capitalize">{q.difficulty}</td>
                    <td className="px-3 py-2 max-w-md truncate">{q.question}</td>
                    <td className="px-3 py-2">
                      <span
                        className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                          q.correct
                            ? "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400"
                            : "bg-destructive/15 text-destructive"
                        }`}
                      >
                        {q.correct ? "PASS" : "FAIL"}
                      </span>
                    </td>
                    <td className="px-3 py-2 font-mono text-xs">
                      {q.failure_category ?? "—"}
                    </td>
                    <td className="px-3 py-2 text-right tabular-nums">{q.latency_ms} ms</td>
                  </tr>
                  {open && (
                    <tr className="bg-muted/20">
                      <td colSpan={6} className="p-4 space-y-3">
                        <div className="text-sm font-medium">{q.question}</div>
                        {q.error && (
                          <div className="text-xs text-destructive">Error: {q.error}</div>
                        )}
                        <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
                          <div>
                            <div className="text-xs font-medium text-muted-foreground mb-1">
                              Gold SQL
                            </div>
                            <pre className="overflow-x-auto rounded border bg-background p-2.5 font-mono text-xs">
                              {q.gold_sql}
                            </pre>
                          </div>
                          <div>
                            <div className="text-xs font-medium text-muted-foreground mb-1">
                              Generated SQL (attempts: {q.attempts})
                            </div>
                            <pre className="overflow-x-auto rounded border bg-background p-2.5 font-mono text-xs">
                              {q.generated_sql ?? "—"}
                            </pre>
                          </div>
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
