"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { QueryTable } from "@/components/QueryTable";

export default function QueriesPage() {
  const queries = useQuery({
    queryKey: ["queries", "all"],
    queryFn: () => api.listQueries(100),
    refetchInterval: 5000,
  });
  return (
    <div className="space-y-4">
      <h1 className="text-xl">Queries</h1>
      <QueryTable rows={queries.data ?? []} />
    </div>
  );
}
