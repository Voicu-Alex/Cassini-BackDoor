// Web push for alerts, server side. Runs in the Worker, so everything is Web Crypto and
// fetch: no Node libraries. Pushes carry no payload (that needs no message encryption);
// the service worker asks /api/push/latest what to show.
import type { SupabaseClient } from "@supabase/supabase-js";

export interface PushConfig {
  publicKey: string;
  privateKey: string;
}
export function pushConfig(): PushConfig | undefined {
  const publicKey = process.env["VAPID_PUBLIC_KEY"];
  const privateKey = process.env["VAPID_PRIVATE_KEY"];
  return publicKey && privateKey ? { publicKey, privateKey } : undefined;
}
// Tables push_subscriptions and push_alerts are created in Lovable Cloud; they are not in
// the generated types until then, so the client is used untyped here.
export async function pushDb(): Promise<SupabaseClient> {
  const { supabaseAdmin } = await import("@/integrations/supabase/client.server");
  return supabaseAdmin as unknown as SupabaseClient;
}

const b64url = (bytes: Uint8Array) =>
  btoa(String.fromCharCode(...bytes))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
const fromB64url = (text: string) =>
  Uint8Array.from(atob(text.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
const utf8 = (text: string) => new TextEncoder().encode(text);

// Only real browser push services are ever contacted: the endpoint comes from the client,
// and the server must not be made to call arbitrary addresses.
const PUSH_HOSTS = [
  /^fcm\.googleapis\.com$/,
  /^updates\.push\.services\.mozilla\.com$/,
  /(^|\.)push\.apple\.com$/,
  /(^|\.)notify\.windows\.com$/,
];
export function allowedEndpoint(endpoint: string): boolean {
  try {
    const url = new URL(endpoint);
    return url.protocol === "https:" && PUSH_HOSTS.some((h) => h.test(url.hostname));
  } catch {
    return false;
  }
}

// The VAPID Authorization header (RFC 8292): a short-lived ES256 token for the push service.
export async function vapidAuthorization(
  endpoint: string,
  config: PushConfig,
  subject: string,
  now = Date.now(),
): Promise<string> {
  const pub = fromB64url(config.publicKey);
  if (pub.length !== 65 || pub[0] !== 4) throw new Error("VAPID public key is not a P-256 point");
  const key = await crypto.subtle.importKey(
    "jwk",
    {
      kty: "EC",
      crv: "P-256",
      x: b64url(pub.slice(1, 33)),
      y: b64url(pub.slice(33, 65)),
      d: config.privateKey,
    },
    { name: "ECDSA", namedCurve: "P-256" },
    false,
    ["sign"],
  );
  const header = b64url(utf8(JSON.stringify({ typ: "JWT", alg: "ES256" })));
  const claims = b64url(
    utf8(
      JSON.stringify({
        aud: new URL(endpoint).origin,
        exp: Math.floor(now / 1000) + 12 * 3600,
        sub: subject,
      }),
    ),
  );
  const signature = new Uint8Array(
    await crypto.subtle.sign({ name: "ECDSA", hash: "SHA-256" }, key, utf8(`${header}.${claims}`)),
  );
  return `vapid t=${header}.${claims}.${b64url(signature)}, k=${config.publicKey}`;
}

export type PushResult = "sent" | "gone" | "failed";
export async function sendPush(
  endpoint: string,
  config: PushConfig,
  subject: string,
): Promise<PushResult> {
  if (!allowedEndpoint(endpoint)) return "gone";
  try {
    const response = await fetch(endpoint, {
      method: "POST",
      headers: {
        Authorization: await vapidAuthorization(endpoint, config, subject),
        TTL: "120",
        Urgency: "high",
        "Content-Length": "0",
      },
    });
    if (response.status === 404 || response.status === 410) return "gone";
    return response.ok ? "sent" : "failed";
  } catch {
    return "failed";
  }
}

// Constant-time comparison of the broadcast key.
export async function sameSecret(given: string, expected: string): Promise<boolean> {
  const digest = async (t: string) =>
    new Uint8Array(await crypto.subtle.digest("SHA-256", utf8(t)));
  const [a, b] = await Promise.all([digest(given), digest(expected)]);
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= (a[i] ?? 0) ^ (b[i] ?? 0);
  return diff === 0;
}
export const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json", "cache-control": "no-store" },
  });
