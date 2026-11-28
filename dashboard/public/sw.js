// Project Icarus service worker. It exists so that phones can show alert notifications
// (Android and iOS only allow them through a service worker), also while the site is
// closed. It caches nothing.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));
// A push carries no text. Ask the server which alerts were just sent and show them; if that
// fails, still show something, because a push must always produce a notification.
self.addEventListener("push", (event) => {
  event.waitUntil(
    (async () => {
      let alerts = [];
      try {
        const response = await fetch("/api/push/latest", { cache: "no-store" });
        if (response.ok) alerts = (await response.json()).alerts ?? [];
      } catch {
        // offline or server down: fall through to the generic notice
      }
      if (!alerts.length)
        alerts = [{ title: "Project Icarus alert", body: "Open the console.", tag: "icarus" }];
      const shown = await self.registration.getNotifications();
      for (const alert of alerts.slice(0, 3)) {
        // the open console may already have shown this one
        if (shown.some((n) => n.tag === alert.tag && n.title === alert.title)) continue;
        await self.registration.showNotification(alert.title, {
          body: alert.body,
          tag: alert.tag,
          icon: "/icon-192.png",
          badge: "/icon-192.png",
          renotify: true,
          vibrate: [200, 100, 200],
        });
      }
    })(),
  );
});
self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((open) => {
      const tab = open.find((c) => c.url.includes("/console")) ?? open[0];
      return tab ? tab.focus() : self.clients.openWindow("/console");
    }),
  );
});
