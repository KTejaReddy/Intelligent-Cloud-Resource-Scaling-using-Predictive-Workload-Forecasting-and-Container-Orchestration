import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { Button, EmptyState, Skeleton } from "./ui";
import type { Meta } from "../types";

export interface Column<T> {
  key: string;
  label: string;
  sortable?: boolean;
  sortKey?: string;
  render?: (row: T) => ReactNode;
  width?: string;
  className?: string;
}

interface DataTableProps<T> {
  columns: Column<T>[];
  data?: T[];
  meta?: Meta;
  loading?: boolean;
  searchPlaceholder?: string;
  onSearch?: (q: string) => void;
  onSort?: (key: string | null) => void;
  sortKey?: string;
  sortDir?: "asc" | "desc";
  onPage?: (page: number) => void;
  pageSize?: number;
  rowKey: (row: T) => string | number;
  emptyTitle?: string;
  emptyMessage?: string;
  toolbar?: ReactNode;
  rowClick?: (row: T) => void;
}

export function DataTable<T>({
  columns,
  data,
  meta,
  loading,
  searchPlaceholder = "Search…",
  onSearch,
  onSort,
  sortKey,
  sortDir,
  onPage,
  rowKey,
  emptyTitle = "No records found",
  emptyMessage,
  toolbar,
  rowClick,
}: DataTableProps<T>) {
  const [query, setQuery] = useState("");
  const [debounced, setDebounced] = useState("");

  useEffect(() => {
    const t = setTimeout(() => setDebounced(query), 350);
    return () => clearTimeout(t);
  }, [query]);

  useEffect(() => {
    onSearch?.(debounced);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debounced]);

  const toggleSort = (col: Column<T>) => {
    if (!col.sortable) return;
    const key = col.sortKey || col.key;
    onSort?.(sortKey === key && sortDir === "asc" ? `-${key}` : key);
  };

  return (
    <div>
      {(onSearch || toolbar) && (
        <div className="mb-3 flex flex-wrap items-center gap-2">
          {onSearch && (
            <div className="relative min-w-[220px] flex-1">
              <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-500">⌕</span>
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={searchPlaceholder}
                className="input-base pl-8"
              />
            </div>
          )}
          {toolbar && <div className="ml-auto flex items-center gap-2">{toolbar}</div>}
        </div>
      )}

      <div className="overflow-x-auto rounded-xl border border-line">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-line bg-base-850">
              {columns.map((col) => (
                <th
                  key={col.key}
                  className="whitespace-nowrap px-3 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500"
                  style={{ width: col.width }}
                >
                  {col.sortable ? (
                    <button onClick={() => toggleSort(col)} className="flex items-center gap-1 hover:text-slate-300">
                      {col.label}
                      <span className="text-[9px]">
                        {sortKey === (col.sortKey || col.key) ? (sortDir === "asc" ? "▲" : "▼") : "↕"}
                      </span>
                    </button>
                  ) : (
                    col.label
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {loading ? (
              Array.from({ length: 8 }).map((_, i) => (
                <tr key={i} className="border-b border-line/50">
                  {columns.map((c) => (
                    <td key={c.key} className="px-3 py-2.5">
                      <Skeleton className="h-4 w-full max-w-[140px]" />
                    </td>
                  ))}
                </tr>
              ))
            ) : !data || data.length === 0 ? (
              <tr>
                <td colSpan={columns.length}>
                  <EmptyState title={emptyTitle} message={emptyMessage} />
                </td>
              </tr>
            ) : (
              data.map((row) => (
                <tr
                  key={rowKey(row)}
                  onClick={rowClick ? () => rowClick(row) : undefined}
                  className="border-b border-line/40 transition-colors last:border-0 hover:bg-indigo-500/[0.05]"
                >
                  {columns.map((col) => (
                    <td key={col.key} className={`whitespace-nowrap px-3 py-2.5 ${col.className || ""}`}>
                      {col.render ? col.render(row) : String((row as Record<string, unknown>)[col.key] ?? "—")}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {meta && meta.total > meta.page_size && (
        <div className="mt-3 flex items-center justify-between text-xs text-slate-500">
          <span>
            Showing {Math.min(meta.total, (meta.page - 1) * meta.page_size + meta.page_size)} of {meta.total.toLocaleString()}
          </span>
          <div className="flex items-center gap-1.5">
            <Button variant="outline" size="xs" disabled={meta.page <= 1} onClick={() => onPage?.(meta.page - 1)}>
              ← Prev
            </Button>
            <span className="px-2 tabular">
              {meta.page} / {meta.pages}
            </span>
            <Button variant="outline" size="xs" disabled={meta.page >= meta.pages} onClick={() => onPage?.(meta.page + 1)}>
              Next →
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}

export function useTableState(initial = { page: 1, sort: "", search: "" }) {
  const [page, setPage] = useState(initial.page);
  const [sort, setSort] = useState(initial.sort);
  const [search, setSearch] = useState(initial.search);
  const [refreshKey, setRefreshKey] = useState(0);
  const refresh = () => setRefreshKey((k) => k + 1);
  return { page, setPage, sort, setSort, search, setSearch, refreshKey, refresh };
}
