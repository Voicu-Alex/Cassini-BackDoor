import { createFileRoute } from "@tanstack/react-router";
import { z } from "zod";
import { json, pushConfig, pushDb, sameSecret, sendPush } from "@/lib/push.server";

const Notice = z.object({
  title: z.string().min(1).max(120),
  body: z.string().max(240),
  tag: z.string().min(1).max(80),
});
// The contact a push service may use about these messages.
const SUBJECT = "https://icarusalert.com";

// The device that runs the scenario announces an alert; every subscribed device is woken.
// Only a caller with the broadcast key may do this.
export const Route = createFileRoute("/api/push/broadcast")({
  server: {
    handlers: {
      POST: async ({ request }) => {
        const config = pushConfig();
        const expected = process.env["PUSH_BROADCAST_KEY"];
        if (!config || !expected) return json({ error: "not configured" }, 503);
        const given = request.headers.get("x-icarus-key") ?? "";
        if (!(await sameSecret(given, expected))) return json({ error: "forbidden" }, 403);
        const notice = Notice.safeParse(await request.json().catch(() => null));
        if (!notice.success) return json({ error: "bad notice" }, 400);
        try {
          const db = await pushDb();
          const saved = await db.from("push_alerts").insert(notice.data);
          if (saved.error) throw saved.error;
          const { data, error } = await db.from("push_subscriptions").select("endpoint");
          if (error) throw error;
          const endpoints = (data ?? []).map((r) => (r as { endpoint: string }).endpoint);
          const results = await Promise.all(endpoints.map((e) => sendPush(e, config, SUBJECT)));
          const gone = endpoints.filter((_, i) => results[i] === "gone");
          if (gone.length) await db.from("push_subscriptions").delete().in("endpoint", gone);
          return json({
            sent: results.filter((r) => r === "sent").length,
            failed: results.filter((r) => r === "failed").length,
            removed: gone.length,
          });
        } catch (e) {
          console.error("[push] broadcast failed", e);
          return json({ error: "storage unavailable" }, 503);
        }
      },
    },
  },
});
