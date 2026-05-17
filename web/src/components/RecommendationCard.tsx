"use client";

import Link from "next/link";
import { Recommendation } from "@/lib/api";
import clsx from "clsx";

const statusClass: Record<Recommendation["status"], string> = {
  pending: "border-warn text-warn",
  accepted: "border-ok text-ok",
  rejected: "border-muted text-muted",
};

export function RecommendationCard({ rec }: { rec: Recommendation }) {
  return (
    <Link
      href={`/recommendations/${rec.id}`}
      className="card block p-4 hover:border-accent transition-colors"
    >
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2">
          <span className={clsx("pill", statusClass[rec.status])}>{rec.status}</span>
          <span className="text-xs text-muted">queryid {rec.queryid}</span>
        </div>
        {rec.projected_improvement_pct !== null && (
          <span className="text-ok font-mono text-sm">
            -{rec.projected_improvement_pct.toFixed(0)}% cost
          </span>
        )}
      </div>
      <div className="font-mono text-xs text-accent truncate">{rec.proposal.ddl}</div>
      <div className="text-sm text-muted mt-1 truncate">{rec.proposal.rationale}</div>
    </Link>
  );
}
