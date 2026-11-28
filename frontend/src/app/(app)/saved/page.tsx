"use client";

import { Trash2 } from "lucide-react";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import type { SavedQuery } from "@/lib/types";

export default function SavedQueriesPage() {
  const [items, setItems] = useState<SavedQuery[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<SavedQuery[]>("/api/saved-queries")
      .then(setItems)
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  const handleDelete = async (id: string) => {
    try {
      await apiFetch(`/api/saved-queries/${id}`, { method: "DELETE" });
      setItems((prev) => prev.filter((item) => item.id !== id));
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <div className="flex-1 p-6 max-w-4xl mx-auto w-full space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Saved Queries</h1>
        <p className="text-sm text-muted-foreground">Reusable SQL queries you saved from chat.</p>
      </div>

      {error && (
        <div className="rounded-md border border-destructive/30 bg-destructive/10 px-4 py-2 text-sm text-destructive">
          {error}
        </div>
      )}

      {loading ? (
        <p className="text-sm text-muted-foreground">Loading saved queries...</p>
      ) : items.length === 0 ? (
        <div className="rounded-lg border p-8 text-center text-sm text-muted-foreground">
          No saved queries yet. Save any query from an answer card in Chat.
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((sq) => (
            <div key={sq.id} className="rounded-lg border bg-card p-4 space-y-2">
              <div className="flex items-start justify-between gap-4">
                <div>
                  <h2 className="font-medium text-sm">{sq.title}</h2>
                  <p className="text-xs text-muted-foreground">{sq.question}</p>
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => handleDelete(sq.id)}
                  aria-label={`Delete ${sq.title}`}
                >
                  <Trash2 className="h-4 w-4 text-muted-foreground hover:text-destructive" />
                </Button>
              </div>
              <pre className="overflow-x-auto rounded-md bg-muted/40 p-2.5 font-mono text-xs">
                {sq.sql}
              </pre>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
