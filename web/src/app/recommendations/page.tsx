"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { RecommendationCard } from "@/components/RecommendationCard";
import clsx from "clsx";

const TABS = ["pending", "accepted", "rejected"] as const;

export default function RecommendationsPage() {
  const [tab, setTab] = useState<(typeof TABS)[number]>("pending");
  const recs = useQuery({
    queryKey: ["recommendations", tab],
    queryFn: () => api.listRecommendations(tab),
    refetchInterval: 5000,
  });
  return (
    <div className="space-y-4">
      <h1 className="text-xl">Recommendations</h1>
      <div className="flex gap-2">
        {TABS.map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={clsx("btn", tab === t && "border-accent text-accent")}
          >
            {t}
          </button>
        ))}
      </div>
      <div className="space-y-3">
        {(recs.data ?? []).map((r) => (
          <RecommendationCard key={r.id} rec={r} />
        ))}
        {recs.data && recs.data.length === 0 && (
          <div className="text-muted text-sm">nothing here</div>
        )}
      </div>
    </div>
  );
}
