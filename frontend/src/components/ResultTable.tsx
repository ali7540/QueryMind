"use client";

import {
  flexRender,
  getCoreRowModel,
  getPaginationRowModel,
  getSortedRowModel,
  useReactTable,
  type ColumnDef,
  type SortingState,
} from "@tanstack/react-table";
import { ArrowUpDown } from "lucide-react";
import { useMemo, useState } from "react";

import { Button } from "@/components/ui/button";
import type { ColumnMeta, JsonScalar } from "@/lib/types";

interface ResultTableProps {
  columns: ColumnMeta[];
  rows: JsonScalar[][];
  truncated?: boolean;
}

type RowRecord = Record<string, JsonScalar>;

export function ResultTable({ columns, rows, truncated = false }: ResultTableProps) {
  const [sorting, setSorting] = useState<SortingState>([]);

  const data = useMemo<RowRecord[]>(() => {
    return rows.map((row) => {
      const rec: RowRecord = {};
      columns.forEach((col, idx) => {
        rec[col.name] = row[idx] ?? null;
      });
      return rec;
    });
  }, [columns, rows]);

  const tableCols = useMemo<ColumnDef<RowRecord>[]>(() => {
    return columns.map((col) => ({
      accessorKey: col.name,
      header: ({ column }) => (
        <button
          type="button"
          onClick={() => column.toggleSorting(column.getIsSorted() === "asc")}
          className="flex items-center gap-1 font-medium text-left hover:text-foreground"
        >
          <span>{col.name}</span>
          <ArrowUpDown className="h-3 w-3 opacity-60" />
        </button>
      ),
      cell: ({ getValue }) => {
        const val = getValue<JsonScalar>();
        if (val === null || val === undefined) {
          return <span className="text-muted-foreground italic">null</span>;
        }
        if (typeof val === "number") {
          return <span className="tabular-nums">{val.toLocaleString()}</span>;
        }
        return <span>{String(val)}</span>;
      },
    }));
  }, [columns]);

  const table = useReactTable({
    data,
    columns: tableCols,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    initialState: { pagination: { pageSize: 15 } },
  });

  if (rows.length === 0) {
    return (
      <div className="rounded-md border px-4 py-6 text-center text-sm text-muted-foreground">
        Query returned 0 rows.
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <div className="overflow-x-auto rounded-md border">
        <table className="w-full text-sm">
          <thead className="bg-muted/50 border-b">
            {table.getHeaderGroups().map((hg) => (
              <tr key={hg.id}>
                {hg.headers.map((header) => (
                  <th
                    key={header.id}
                    className="px-3 py-2 text-left text-xs font-medium text-muted-foreground whitespace-nowrap"
                  >
                    {header.isPlaceholder
                      ? null
                      : flexRender(header.column.columnDef.header, header.getContext())}
                  </th>
                ))}
              </tr>
            ))}
          </thead>
          <tbody className="divide-y">
            {table.getRowModel().rows.map((row) => (
              <tr key={row.id} className="hover:bg-muted/30">
                {row.getVisibleCells().map((cell) => (
                  <td key={cell.id} className="px-3 py-2 whitespace-nowrap">
                    {flexRender(cell.column.columnDef.cell, cell.getContext())}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="flex items-center justify-between text-xs text-muted-foreground">
        <span>
          Showing {rows.length} row{rows.length === 1 ? "" : "s"}
          {truncated ? " (truncated at limit)" : ""}
        </span>
        {table.getPageCount() > 1 && (
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => table.previousPage()}
              disabled={!table.getCanPreviousPage()}
            >
              Prev
            </Button>
            <span>
              Page {table.getState().pagination.pageIndex + 1} of {table.getPageCount()}
            </span>
            <Button
              variant="outline"
              size="sm"
              onClick={() => table.nextPage()}
              disabled={!table.getCanNextPage()}
            >
              Next
            </Button>
          </div>
        )}
      </div>
    </div>
  );
}
