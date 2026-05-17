"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { QueryTable } from "@/components/QueryTable";
import { RecommendationCard } from "@/components/RecommendationCard";

function Stat({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <div className="card p-4">
      <div className="text-xs text-muted">{label}</div>
      <div className="text-2xl font-mono mt-1">{value}</div>
      {hint && <div className="text-xs text-muted mt-1">{hint}</div>}
    </div>
  );
}

export default function OverviewPage() {
  const queries = useQuery({ queryKey: ["queries"], queryFn: () => api.listQueries(10), refetchInterval: 5000 });
  const pending = useQuery({
    queryKey: ["recommendations", "pending"],
    queryFn: () => api.listRecommendations("pending"),
    refetchInterval: 5000,
  });

  const seqScanCount = queries.data?.filter((q) => q.has_seq_scan).length ?? 0;

  return (
    <div className="space-y-6">
      <h1 className="text-xl">Overview</h1>
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Stat label="Observed queries" value={queries.data?.length ?? 0} hint="latest snapshot per queryid" />
        <Stat label="Queries with seq scan" value={seqScanCount} hint="candidates for indexing" />
        <Stat label="Pending recommendations" value={pending.data?.length ?? 0} />
      </div>

      <section>
        <h2 className="text-lg mb-3">Top slow queries</h2>
        <QueryTable rows={queries.data ?? []} />
      </section>

      <section>
        <h2 className="text-lg mb-3">Pending recommendations</h2>
        <div className="space-y-3">
          {(pending.data ?? []).slice(0, 5).map((r) => (
            <RecommendationCard key={r.id} rec={r} />
          ))}
          {pending.data && pending.data.length === 0 && (
            <div className="text-muted text-sm">nothing pending — agent is quiet</div>
          )}
        </div>
      </section>
    </div>
  );
}
