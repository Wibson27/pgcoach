"use client";

import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { PlanSnapshot } from "@/lib/api";

export function PlanCostChart({ plans }: { plans: PlanSnapshot[] }) {
  // plans arrive newest-first; reverse for chronological x-axis.
  const data = [...plans].reverse().map((p) => ({
    t: new Date(p.captured_at).toLocaleTimeString(),
    cost: p.total_cost,
  }));
  if (data.length === 0) {
    return <div className="text-muted text-sm">no plan history</div>;
  }
  return (
    <div className="card p-4 h-64">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data}>
          <CartesianGrid stroke="#1f262e" strokeDasharray="3 3" />
          <XAxis dataKey="t" stroke="#7a8290" fontSize={11} />
          <YAxis stroke="#7a8290" fontSize={11} />
          <Tooltip
            contentStyle={{
              background: "#14181d",
              border: "1px solid #1f262e",
              fontSize: 12,
            }}
          />
          <Line type="monotone" dataKey="cost" stroke="#4ea1ff" strokeWidth={2} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
