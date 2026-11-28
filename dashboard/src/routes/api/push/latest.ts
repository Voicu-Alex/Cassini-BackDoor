import { createFileRoute } from "@tanstack/react-router";
import { json, pushDb } from "@/lib/push.server";

// What a phone shows when a push wakes it: the alerts sent in the last two minutes.
export const Route = createFileRoute("/api/push/latest")({
  server: {
    handlers: {
      GET: async () => {
        try {
          const db = await pushDb();
          const since = new Date(Date.now() - 120_000).toISOString();
          const { data, error } = await db
            .from("push_alerts")
            .select("title, body, tag, created_at")
            .gte("created_at", since)
            .order("created_at", { ascending: false })
            .limit(5);
          if (error) throw error;
          return json({ alerts: data ?? [] });
        } catch (e) {
          console.error("[push] latest failed", e);
          return json({ alerts: [] }, 503);
        }
      },
    },
  },
});
