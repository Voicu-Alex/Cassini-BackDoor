import { createFileRoute } from "@tanstack/react-router";
import { z } from "zod";
import { allowedEndpoint, json, pushConfig, pushDb } from "@/lib/push.server";

const Subscription = z.object({
  endpoint: z.string().url().max(1000),
  keys: z.object({ p256dh: z.string().max(200), auth: z.string().max(100) }),
});
const MAX_SUBSCRIPTIONS = 300;

// A device that turned notifications on is saved here; turning them off removes it.
export const Route = createFileRoute("/api/push/subscribe")({
  server: {
    handlers: {
      POST: async ({ request }) => {
        if (!pushConfig()) return json({ error: "not configured" }, 503);
        const parsed = Subscription.safeParse(await request.json().catch(() => null));
        if (!parsed.success || !allowedEndpoint(parsed.data.endpoint))
          return json({ error: "not a push subscription" }, 400);
        try {
          const db = await pushDb();
          const { count } = await db
            .from("push_subscriptions")
            .select("endpoint", { count: "exact", head: true });
          if ((count ?? 0) >= MAX_SUBSCRIPTIONS) return json({ error: "full" }, 429);
          const { error } = await db.from("push_subscriptions").upsert({
            endpoint: parsed.data.endpoint,
            p256dh: parsed.data.keys.p256dh,
            auth: parsed.data.keys.auth,
          });
          if (error) throw error;
          return json({ ok: true });
        } catch (e) {
          console.error("[push] subscribe failed", e);
          return json({ error: "storage unavailable" }, 503);
        }
      },
      DELETE: async ({ request }) => {
        const body = z
          .object({ endpoint: z.string().url().max(1000) })
          .safeParse(await request.json().catch(() => null));
        if (!body.success) return json({ error: "bad request" }, 400);
        try {
          const db = await pushDb();
          await db.from("push_subscriptions").delete().eq("endpoint", body.data.endpoint);
          return json({ ok: true });
        } catch (e) {
          console.error("[push] unsubscribe failed", e);
          return json({ error: "storage unavailable" }, 503);
        }
      },
    },
  },
});
