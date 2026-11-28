// System notifications for alerts, on laptops, phones and tablets. They are raised by the
// open console (in the foreground or in a background tab); there is no push server, so a
// closed console sends nothing.
export type NotifyState = "unsupported" | "off" | "on" | "blocked";
const KEY = "icarus-notify";

export function notifySupported(): boolean {
  return typeof window !== "undefined" && "Notification" in window;
}
// iPhone and iPad only offer notifications to a site added to the Home Screen.
export function needsHomeScreen(): boolean {
  if (typeof navigator === "undefined" || notifySupported()) return false;
  return /iPad|iPhone|iPod/.test(navigator.userAgent) || navigator.maxTouchPoints > 1;
}
export function notifyState(): NotifyState {
  if (!notifySupported()) return "unsupported";
  if (Notification.permission === "denied") return "blocked";
  let wanted = false;
  try {
    wanted = localStorage.getItem(KEY) === "on";
  } catch {
    // storage unavailable: off until asked again
  }
  return Notification.permission === "granted" && wanted ? "on" : "off";
}
function remember(on: boolean) {
  try {
    localStorage.setItem(KEY, on ? "on" : "off");
  } catch {
    // not remembered across visits
  }
}
async function worker(): Promise<ServiceWorkerRegistration | undefined> {
  if (!("serviceWorker" in navigator)) return undefined;
  try {
    await navigator.serviceWorker.register("/sw.js");
    return await navigator.serviceWorker.ready;
  } catch {
    return undefined;
  }
}
// Must be called from a tap or click: browsers only ask for permission then.
export async function enableNotifications(): Promise<NotifyState> {
  if (!notifySupported()) return "unsupported";
  const permission = await Notification.requestPermission();
  if (permission !== "granted") {
    remember(false);
    return permission === "denied" ? "blocked" : "off";
  }
  remember(true);
  await worker();
  return "on";
}
export function disableNotifications(): NotifyState {
  remember(false);
  void unsubscribePush();
  return notifyState();
}

// ---- Push: notifications that arrive with the site closed ----
// The device is registered with the browser's push service and saved on our server. When the
// server has no push set up, every call here fails quietly and only the notifications raised
// by the open page remain.
const LEAD_KEY = "icarus-lead-key";
const bytes = (b64url: string) =>
  Uint8Array.from(atob(b64url.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
export type PushState = "subscribed" | "unavailable";
export async function subscribePush(): Promise<PushState> {
  try {
    const registration = await worker();
    if (!registration || !("pushManager" in registration)) return "unavailable";
    const response = await fetch("/api/push/key");
    if (!response.ok) return "unavailable";
    const { key } = (await response.json()) as { key: string | null };
    if (!key) return "unavailable";
    const subscription =
      (await registration.pushManager.getSubscription()) ??
      (await registration.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: bytes(key),
      }));
    const saved = await fetch("/api/push/subscribe", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(subscription.toJSON()),
    });
    return saved.ok ? "subscribed" : "unavailable";
  } catch {
    return "unavailable";
  }
}
export async function unsubscribePush(): Promise<void> {
  try {
    const registration = await navigator.serviceWorker?.getRegistration();
    const subscription = await registration?.pushManager?.getSubscription();
    if (!subscription) return;
    await fetch("/api/push/subscribe", {
      method: "DELETE",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ endpoint: subscription.endpoint }),
    });
    await subscription.unsubscribe();
  } catch {
    // nothing to undo
  }
}
// The device that runs the scenario for everyone holds the broadcast key. It is given once
// in the address (/console?lead=KEY), kept on the device and taken out of the address bar.
export function leadKey(): string | undefined {
  if (typeof window === "undefined") return undefined;
  try {
    const url = new URL(window.location.href);
    const given = url.searchParams.get("lead");
    if (given !== null) {
      if (given) localStorage.setItem(LEAD_KEY, given);
      else localStorage.removeItem(LEAD_KEY);
      url.searchParams.delete("lead");
      window.history.replaceState(null, "", url.toString());
    }
    return localStorage.getItem(LEAD_KEY) ?? undefined;
  } catch {
    return undefined;
  }
}
// Returns how many devices were reached, or undefined when the server refused or is not set up.
export async function broadcast(notice: AlertNotice, key: string): Promise<number | undefined> {
  try {
    const response = await fetch("/api/push/broadcast", {
      method: "POST",
      headers: { "content-type": "application/json", "x-icarus-key": key },
      body: JSON.stringify(notice),
    });
    if (!response.ok) return undefined;
    return ((await response.json()) as { sent?: number }).sent ?? 0;
  } catch {
    return undefined;
  }
}
export interface AlertNotice {
  title: string;
  body: string;
  // one notification per tag: a later notice with the same tag replaces the earlier one
  tag: string;
}
export async function notify(notice: AlertNotice): Promise<boolean> {
  if (notifyState() !== "on") return false;
  const options = {
    body: notice.body,
    tag: notice.tag,
    icon: "/icon-192.png",
    badge: "/icon-192.png",
    renotify: true,
    vibrate: [200, 100, 200],
  } as NotificationOptions;
  try {
    const registration = await worker();
    if (registration) await registration.showNotification(notice.title, options);
    else new Notification(notice.title, options);
    return true;
  } catch {
    try {
      new Notification(notice.title, options);
      return true;
    } catch {
      return false;
    }
  }
}
// The notices owed for the alerts on screen, given the keys already sent.
export function alertNotices(
  alerts: { id: string; site: string; eta_s: number | undefined; impact: boolean }[],
  sent: Set<string>,
  simulated: boolean,
): AlertNotice[] {
  const clock = (s: number) =>
    `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(Math.round(s) % 60).padStart(2, "0")}`;
  const out: AlertNotice[] = [];
  for (const a of alerts) {
    const key = `${a.id}:${a.impact ? "impact" : "alert"}`;
    if (sent.has(key)) continue;
    sent.add(key);
    const tail = simulated ? " · simulated" : "";
    out.push(
      a.impact
        ? {
            title: `Possible impact · ${a.site}`,
            body: `Armed drone went silent inside the protection zone${tail}`,
            tag: `icarus-${a.id}`,
          }
        : {
            title: `Alert · ${a.site}`,
            body: `Armed drone${a.eta_s !== undefined ? `, ETA ${clock(a.eta_s)}` : ""}. Shelter staff, stop transfers${tail}`,
            tag: `icarus-${a.id}`,
          },
    );
  }
  return out;
}
