"use client";

import { Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { ResultTable } from "@/components/ResultTable";
import { UploadDropzone } from "@/components/UploadDropzone";
import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import type { ColumnMeta, Datasource, JsonScalar } from "@/lib/types";

interface PreviewData {
  columns: ColumnMeta[];
  rows: JsonScalar[][];
}

export default function DataSourcesPage() {
  const [datasources, setDatasources] = useState<Datasource[]>([]);
  const [selected, setSelected] = useState<Datasource | null>(null);
  const [preview, setPreview] = useState<PreviewData | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadList = useCallback(async () => {
    const list = await apiFetch<Datasource[]>("/api/datasources");
    setDatasources(list);
    return list;
  }, []);

  useEffect(() => {
    let active = true;
    apiFetch<Datasource[]>("/api/datasources")
      .then((list) => {
        if (active) setDatasources(list);
      })
      .catch((err) => {
        if (active) setError(getErrorMessage(err));
      });
    return () => {
      active = false;
    };
  }, []);

  // Poll while any CSV datasource is processing
  useEffect(() => {
    const hasProcessing = datasources.some((d) => d.status === "processing");
    if (!hasProcessing) return;
    const timer = setInterval(() => {
      void loadList();
    }, 2000);
    return () => clearInterval(timer);
  }, [datasources, loadList]);

  const handleInspect = async (ds: Datasource) => {
    setError(null);
    try {
      const detail = await apiFetch<Datasource>(`/api/datasources/${ds.id}`);
      setSelected(detail);
      if (detail.status === "ready") {
        const prev = await apiFetch<PreviewData>(`/api/datasources/${ds.id}/preview`);
        setPreview(prev);
      } else {
        setPreview(null);
      }
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const handleDelete = async (id: string) => {
    setError(null);
    try {
      await apiFetch(`/api/datasources/${id}`, { method: "DELETE" });
      setDatasources((prev) => prev.filter((d) => d.id !== id));
      if (selected?.id === id) {
        setSelected(null);
        setPreview(null);
      }
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <div className="flex-1 p-6 max-w-5xl mx-auto w-full space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Data Sources</h1>
        <p className="text-sm text-muted-foreground">
          Upload CSV files or inspect built-in datasets.
        </p>
      </div>

      <UploadDropzone
        onUploaded={(ds) => {
          setDatasources((prev) => [ds, ...prev]);
        }}
      />

      {error && (
        <div className="rounded-md border border-destructive/30 bg-destructive/10 px-4 py-2 text-sm text-destructive">
          {error}
        </div>
      )}

      <div className="space-y-2">
        <h2 className="text-sm font-medium text-muted-foreground">Available Data Sources</h2>
        <div className="divide-y rounded-lg border bg-card">
          {datasources.map((ds) => (
            <div key={ds.id} className="flex items-center justify-between p-4 gap-4">
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className="font-medium text-sm">{ds.name}</span>
                  <span className="rounded-full bg-muted px-2 py-0.5 text-[11px] uppercase">
                    {ds.kind}
                  </span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[11px] ${
                      ds.status === "ready"
                        ? "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400"
                        : ds.status === "failed"
                          ? "bg-destructive/15 text-destructive"
                          : "bg-amber-500/15 text-amber-600"
                    }`}
                  >
                    {ds.status}
                  </span>
                </div>
                {ds.error && <p className="text-xs text-destructive mt-1">{ds.error}</p>}
              </div>

              <div className="flex items-center gap-2">
                <Button variant="outline" size="sm" onClick={() => void handleInspect(ds)}>
                  Inspect
                </Button>
                {ds.kind === "csv" && (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => void handleDelete(ds.id)}
                    aria-label={`Delete ${ds.name}`}
                  >
                    <Trash2 className="h-4 w-4 text-muted-foreground hover:text-destructive" />
                  </Button>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      {selected && (
        <div className="rounded-lg border bg-card p-4 space-y-4">
          <h3 className="text-base font-semibold">{selected.name} — Schema</h3>
          {(selected.tables ?? []).map((tbl) => (
            <div key={tbl.name} className="space-y-1">
              <div className="text-sm font-medium">
                {tbl.name}{" "}
                <span className="text-xs text-muted-foreground">
                  ({tbl.row_count.toLocaleString()} rows)
                </span>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {tbl.columns.map((c) => (
                  <span key={c.name} className="rounded border px-2 py-0.5 text-xs font-mono">
                    {c.name}: {c.type}
                  </span>
                ))}
              </div>
            </div>
          ))}

          {preview && preview.columns.length > 0 && (
            <div className="space-y-2">
              <h4 className="text-sm font-medium">Preview (first 20 rows)</h4>
              <ResultTable columns={preview.columns} rows={preview.rows} />
            </div>
          )}
        </div>
      )}
    </div>
  );
}
