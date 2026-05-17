"use client";

import { useQuery } from "@tanstack/react-query";
import { useParams } from "next/navigation";
import { api } from "@/lib/api";
import { PlanCostChart } from "@/components/PlanCostChart";

export default function QueryDetailPage() {
  const params = useParams<{ queryid: string }>();
  const queryid = Number(params.queryid);
  const detail = useQuery({
    queryKey: ["query", queryid],
    queryFn: () => api.getQuery(queryid),
    refetchInterval: 5000,
  });

  const d = detail.data;

  return (
    <div className="space-y-4">
      <h1 className="text-xl">Query {queryid}</h1>
      {d && (
        <>
          <div className="card p-4">
            <pre className="text-xs overflow-x-auto">{d.query_text}</pre>
          </div>
          <h2 className="text-lg">Plan cost over time</h2>
          <PlanCostChart plans={d.plans} />
          <h2 className="text-lg">Latest plan</h2>
          <div className="card p-4 overflow-x-auto">
            <pre className="text-xs">
              {d.plans[0] ? JSON.stringify(d.plans[0].plan, null, 2) : "no plan captured yet"}
            </pre>
          </div>
        </>
      )}
    </div>
  );
}
