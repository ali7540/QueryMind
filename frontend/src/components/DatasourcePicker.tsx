"use client";

import type { Datasource } from "@/lib/types";

interface DatasourcePickerProps {
  datasources: Datasource[];
  selectedId: string;
  onChange: (id: string) => void;
  disabled?: boolean;
}

export function DatasourcePicker({
  datasources,
  selectedId,
  onChange,
  disabled = false,
}: DatasourcePickerProps) {
  return (
    <div className="flex items-center gap-2">
      <label htmlFor="datasource-picker" className="text-xs font-medium text-muted-foreground">
        Data source
      </label>
      <select
        id="datasource-picker"
        value={selectedId}
        disabled={disabled || datasources.length === 0}
        onChange={(e) => onChange(e.target.value)}
        className="rounded-md border bg-background px-2.5 py-1.5 text-sm outline-none focus:ring-2 focus:ring-ring disabled:opacity-50"
      >
        {datasources.map((ds) => (
          <option key={ds.id} value={ds.id} disabled={ds.status !== "ready"}>
            {ds.name} ({ds.kind === "builtin" ? "Built-in" : ds.status})
          </option>
        ))}
      </select>
    </div>
  );
}
