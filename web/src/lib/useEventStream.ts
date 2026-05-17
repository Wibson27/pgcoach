"use client";

import { useEffect, useRef, useState } from "react";
import { API_BASE } from "./api";

type Event = { type: string; data: unknown };

export function useEventStream() {
  const [lastEvent, setLastEvent] = useState<Event | null>(null);
  const [connected, setConnected] = useState(false);
  const esRef = useRef<EventSource | null>(null);

  useEffect(() => {
    const es = new EventSource(`${API_BASE}/api/events/stream`);
    esRef.current = es;
    es.onopen = () => setConnected(true);
    es.onerror = () => setConnected(false);

    const types = ["observation", "regression", "recommendation", "recommendation_decided"];
    for (const t of types) {
      es.addEventListener(t, (e: MessageEvent) => {
        try {
          setLastEvent({ type: t, data: JSON.parse(e.data) });
        } catch {
          setLastEvent({ type: t, data: e.data });
        }
      });
    }
    return () => {
      es.close();
      esRef.current = null;
    };
  }, []);

  return { lastEvent, connected };
}
