"use client";

import Link from "next/link";
import { QueryListItem } from "@/lib/api";

function truncate(s: string, n: number) {
  if (s.length <= n) return s;
  return s.slice(0, n) + "…";
}

export function QueryTable({ rows }: { rows: QueryListItem[] }) {
  return (
    <div className="card overflow-hidden">
      <table className="w-full text-sm">
        <thead className="bg-bg/40 text-muted text-left">
          <tr>
            <th className="px-3 py-2 font-medium">Query</th>
            <th className="px-3 py-2 font-medium text-right">Calls</th>
            <th className="px-3 py-2 font-medium text-right">Mean (ms)</th>
            <th className="px-3 py-2 font-medium text-right">Total (ms)</th>
            <th className="px-3 py-2 font-medium text-right">Cost</th>
            <th className="px-3 py-2 font-medium">Flags</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.queryid} className="border-t border-border hover:bg-bg/30">
              <td className="px-3 py-2">
                <Link href={`/queries/${r.queryid}`} className="font-mono text-xs text-accent">
                  {truncate(r.query_text.replace(/\s+/g, " "), 90)}
                </Link>
              </td>
              <td className="px-3 py-2 text-right tabular-nums">{r.calls.toLocaleString()}</td>
              <td className="px-3 py-2 text-right tabular-nums">{r.mean_exec_ms.toFixed(2)}</td>
              <td className="px-3 py-2 text-right tabular-nums">{r.total_exec_ms.toFixed(0)}</td>
              <td className="px-3 py-2 text-right tabular-nums">
                {r.latest_total_cost ? r.latest_total_cost.toFixed(0) : "—"}
              </td>
              <td className="px-3 py-2">
                {r.has_seq_scan && (
                  <span className="pill border-warn text-warn">seq scan</span>
                )}
              </td>
            </tr>
          ))}
          {rows.length === 0 && (
            <tr>
              <td colSpan={6} className="px-3 py-8 text-center text-muted">
                no queries observed yet — give the worker a minute
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
