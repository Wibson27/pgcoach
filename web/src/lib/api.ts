export const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";
export const API_TOKEN = process.env.NEXT_PUBLIC_API_TOKEN ?? "";

export type QueryListItem = {
  queryid: number;
  query_text: string;
  calls: number;
  total_exec_ms: number;
  mean_exec_ms: number;
  rows: number;
  has_seq_scan: boolean;
  latest_total_cost: number | null;
  observed_at: string;
};

export type PlanSnapshot = {
  id: number;
  total_cost: number;
  has_seq_scan: boolean;
  captured_at: string;
  plan: Record<string, unknown>;
};

export type QueryDetail = {
  queryid: number;
  query_text: string;
  plans: PlanSnapshot[];
};

export type Recommendation = {
  id: number;
  queryid: number;
  kind: string;
  proposal: { table: string; columns: string[]; ddl: string; rationale: string };
  hypothetical_plan: Record<string, unknown> | null;
  projected_improvement_pct: number | null;
  writeup_md: string;
  status: "pending" | "accepted" | "rejected";
  created_at: string;
  decided_at: string | null;
};

async function http<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${API_TOKEN}`,
      ...(init.headers ?? {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`${res.status} ${res.statusText} ${path}`);
  }
  return (await res.json()) as T;
}

export const api = {
  listQueries: (limit = 50) => http<QueryListItem[]>(`/api/queries?limit=${limit}`),
  getQuery: (queryid: number) => http<QueryDetail>(`/api/queries/${queryid}`),
  listRecommendations: (status?: string) =>
    http<Recommendation[]>(
      `/api/recommendations${status ? `?status=${status}` : ""}`,
    ),
  getRecommendation: (id: number) => http<Recommendation>(`/api/recommendations/${id}`),
  acceptRecommendation: (id: number) =>
    http<Recommendation>(`/api/recommendations/${id}/accept`, { method: "POST" }),
  rejectRecommendation: (id: number) =>
    http<Recommendation>(`/api/recommendations/${id}/reject`, { method: "POST" }),
};
