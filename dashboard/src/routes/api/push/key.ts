import { createFileRoute } from "@tanstack/react-router";
import { json, pushConfig } from "@/lib/push.server";

// The public half of the signing key, which a browser needs to subscribe.
export const Route = createFileRoute("/api/push/key")({
  server: {
    handlers: {
      GET: () => {
        const config = pushConfig();
        // null when push is not set up: the page then keeps to its own notifications
        return json({ key: config?.publicKey ?? null });
      },
    },
  },
});
