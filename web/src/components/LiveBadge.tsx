"use client";

import { useEventStream } from "@/lib/useEventStream";
import clsx from "clsx";

export function LiveBadge() {
  const { connected, lastEvent } = useEventStream();
  return (
    <div className="flex items-center gap-3 text-xs text-muted">
      <span className={clsx("pill", connected ? "border-ok text-ok" : "border-danger text-danger")}>
        <span className={clsx("w-2 h-2 rounded-full mr-1.5", connected ? "bg-ok" : "bg-danger")} />
        {connected ? "live" : "offline"}
      </span>
      {lastEvent && (
        <span className="font-mono truncate max-w-[280px]">
          {lastEvent.type}: {JSON.stringify(lastEvent.data)}
        </span>
      )}
    </div>
  );
}
