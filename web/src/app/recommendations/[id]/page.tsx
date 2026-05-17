"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useParams, useRouter } from "next/navigation";
import ReactMarkdown from "react-markdown";
import { api } from "@/lib/api";

export default function RecommendationDetailPage() {
  const params = useParams<{ id: string }>();
  const id = Number(params.id);
  const router = useRouter();
  const qc = useQueryClient();

  const rec = useQuery({ queryKey: ["recommendation", id], queryFn: () => api.getRecommendation(id) });

  const accept = useMutation({
    mutationFn: () => api.acceptRecommendation(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["recommendation", id] });
      qc.invalidateQueries({ queryKey: ["recommendations"] });
    },
  });
  const reject = useMutation({
    mutationFn: () => api.rejectRecommendation(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["recommendation", id] });
      qc.invalidateQueries({ queryKey: ["recommendations"] });
    },
  });

  const d = rec.data;

  return (
    <div className="space-y-4 max-w-3xl">
      <button onClick={() => router.back()} className="text-sm text-muted hover:text-fg">
        ← back
      </button>
      {d && (
        <>
          <div className="flex items-center justify-between">
            <h1 className="text-xl">Recommendation {d.id}</h1>
            <span className="pill border-border text-muted">{d.status}</span>
          </div>
          <div className="card p-4">
            <div className="text-xs text-muted">Proposed DDL</div>
            <pre className="text-sm font-mono text-accent overflow-x-auto mt-1">{d.proposal.ddl}</pre>
          </div>
          <div className="card p-6 prose prose-invert prose-sm max-w-none">
            <ReactMarkdown>{d.writeup_md}</ReactMarkdown>
          </div>
          {d.status === "pending" && (
            <div className="flex gap-2">
              <button
                className="btn btn-primary"
                onClick={() => accept.mutate()}
                disabled={accept.isPending}
              >
                Accept
              </button>
              <button
                className="btn btn-danger"
                onClick={() => reject.mutate()}
                disabled={reject.isPending}
              >
                Reject
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
