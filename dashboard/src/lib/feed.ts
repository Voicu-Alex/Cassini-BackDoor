import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { alertLevel } from "./alertRules";
import {
  loadFile,
  parseMessage,
  parseReplay,
  parseSettlements,
  parseSites,
  parseZones,
} from "./data";
import { buildState, trimLead } from "./state";
import {
  loadText,
  NO_SPACE,
  parseHotspots,
  parseVessels,
  parseWatchlist,
  type SpaceData,
} from "./space";
import type { Collection, Message, Replay, SettlementFeature, SiteFeature, Zones } from "./types";
export type Source = "replay" | "live";
// Recorded incursions, each written by `python -m dtrack.replay` in the main repository.
export const SCENARIOS = [
  { id: "border", label: "Over the Danube border · Tulcea", file: "/data/replay.json" },
  { id: "sea", label: "A wave from the sea · Constanța and Midia", file: "/data/replay_sea.json" },
] as const;
export type ScenarioId = (typeof SCENARIOS)[number]["id"];
const PICTURE_STEP_MS = 1000;
const LIVE_HISTORY = 5000;
const NO_MESSAGES: Message[] = [];
const NO_ZONES: Zones = { zones: [] };
import { NO_PLAN, parseNodePlan, parseNodesMap, parseWhy, siteCentre, type Plan } from "./plan";
export function useFeed() {
  const wsUrl = import.meta.env["VITE_WS_URL"] as string | undefined;
  const [source, setSource] = useState<Source>("replay");
  const [scenario, setScenario] = useState<ScenarioId>("border");
  const [replay, setReplay] = useState<Replay>();
  const [sites, setSites] = useState<Collection<SiteFeature>>({
    type: "FeatureCollection",
    features: [],
  });
  const [settlements, setSettlements] = useState<Collection<SettlementFeature>>({
    type: "FeatureCollection",
    features: [],
  });
  const [space, setSpace] = useState<SpaceData>(NO_SPACE);
  const [zones, setZones] = useState<Zones>(NO_ZONES);
  const [plan, setPlan] = useState<Plan>(NO_PLAN);
  const [errors, setErrors] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [liveMessages, setLiveMessages] = useState<Message[]>([]);
  const [connection, setConnection] = useState("Disconnected");
  const [liveTime, setLiveTime] = useState(0);
  const lastFrame = useRef<number | null>(null);
  // Live clock: the time of the newest message, advanced by the wall clock since it arrived.
  const liveAnchor = useRef<{ message: number; wall: number } | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    const jobs = [
      loadFile("/data/sites.geojson", parseSites, controller.signal).then(setSites),
      loadFile("/data/spillover.geojson", parseSettlements, controller.signal).then(setSettlements),
      loadFile("/data/zones_of_interest.geojson", parseZones, controller.signal).then(setZones),
      loadFile("/data/nodes_plan.geojson", parseNodePlan, controller.signal).then((v) =>
        setPlan((p) => ({ ...p, ...v, nodes: { ...p.nodes, ...v.nodes } })),
      ),
      // the sea nodes add to the land plan; the plan's horizon stays the land one
      loadFile("/data/sea_nodes.geojson", parseNodePlan, controller.signal).then((v) =>
        setPlan((p) => ({ ...p, nodes: { ...p.nodes, ...v.nodes } })),
      ),
      loadFile("/data/nodes_map.json", parseNodesMap, controller.signal).then((v) =>
        setPlan((p) => ({ ...p, ...v })),
      ),
      loadFile("/data/why.json", parseWhy, controller.signal).then((why) =>
        setPlan((p) => ({ ...p, why })),
      ),
      loadText("/data/next_week_watchlist.csv", parseWatchlist, controller.signal).then(
        (watchlist) => setSpace((p) => ({ ...p, watchlist })),
      ),
      loadText("/data/h3_hotspots.csv", parseHotspots, controller.signal).then((hotspots) =>
        setSpace((p) => ({ ...p, hotspots })),
      ),
      loadText("/data/sar_vessel_scan.csv", parseVessels, controller.signal).then((vessels) =>
        setSpace((p) => ({ ...p, vessels })),
      ),
    ];
    Promise.allSettled(jobs).then((results) => {
      if (controller.signal.aborted) return;
      setErrors((previous) => [
        ...previous,
        ...results.flatMap((r) =>
          r.status === "rejected"
            ? [String(r.reason instanceof Error ? r.reason.message : r.reason)]
            : [],
        ),
      ]);
    });
    return () => controller.abort();
  }, []);
  // The recording is loaded again whenever another scenario is chosen.
  useEffect(() => {
    const controller = new AbortController();
    const file = SCENARIOS.find((s) => s.id === scenario)?.file ?? SCENARIOS[0].file;
    setPlaying(false);
    setLoading(true);
    loadFile(file, parseReplay, controller.signal)
      .then((loaded) => {
        const r = trimLead(loaded);
        setReplay(r);
        setTime(Date.parse(r.meta.t_start));
        setErrors((previous) => previous.filter((e) => !e.startsWith("/data/replay")));
        setLoading(false);
      })
      .catch((error) => {
        if (controller.signal.aborted) return;
        setErrors((previous) => [
          ...previous.filter((e) => !e.startsWith("/data/replay")),
          String(error instanceof Error ? error.message : error),
        ]);
        setLoading(false);
      });
    return () => controller.abort();
  }, [scenario]);
  useEffect(() => {
    if (!playing || source !== "replay" || !replay) {
      lastFrame.current = null;
      return;
    }
    let frame = 0;
    const tick = (now: number) => {
      const delta = lastFrame.current === null ? 0 : now - lastFrame.current;
      lastFrame.current = now;
      setTime((t) => {
        const next = Math.min(t + delta * speed, Date.parse(replay.meta.t_end));
        if (next === Date.parse(replay.meta.t_end)) setPlaying(false);
        return next;
      });
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(frame);
      lastFrame.current = null;
    };
  }, [playing, speed, replay, source]);
  useEffect(() => {
    if (source !== "live" || !wsUrl) return;
    let stopped = false;
    let socket: WebSocket | undefined;
    let retry: ReturnType<typeof setTimeout> | undefined;
    let attempts = 0;
    const connect = () => {
      if (stopped) return;
      setConnection(attempts ? "Reconnecting" : "Connecting");
      try {
        socket = new WebSocket(wsUrl);
      } catch {
        setConnection("Connection error");
        retry = setTimeout(connect, Math.min(30_000, 1000 * 2 ** attempts++));
        return;
      }
      socket.onopen = () => {
        attempts = 0;
        setConnection("Connected");
      };
      socket.onmessage = (event) => {
        try {
          if (typeof event.data !== "string") throw new Error("Expected a JSON text frame");
          const message = parseMessage(JSON.parse(event.data));
          const at = Date.parse(message.t_utc);
          if (!liveAnchor.current || at > liveAnchor.current.message)
            liveAnchor.current = { message: at, wall: Date.now() };
          setLiveMessages((previous) => [...previous.slice(-(LIVE_HISTORY - 1)), message]);
        } catch (error) {
          setErrors((previous) => [
            ...previous.filter((e) => !e.startsWith("Live feed:")),
            `Live feed: ${error instanceof Error ? error.message : "Malformed message"}`,
          ]);
        }
      };
      socket.onerror = () => setConnection("Connection error");
      socket.onclose = () => {
        if (stopped) return;
        setConnection("Reconnecting");
        retry = setTimeout(connect, Math.min(30_000, 1000 * 2 ** attempts++));
      };
    };
    connect();
    const now = () =>
      liveAnchor.current
        ? liveAnchor.current.message + (Date.now() - liveAnchor.current.wall)
        : Date.now();
    setLiveTime(now());
    const clock = setInterval(() => setLiveTime(now()), 250);
    return () => {
      stopped = true;
      clearInterval(clock);
      if (retry) clearTimeout(retry);
      socket?.close();
    };
  }, [source, wsUrl]);
  const currentTime = source === "replay" ? time : liveTime;
  const messages = source === "replay" ? (replay?.messages ?? NO_MESSAGES) : liveMessages;
  // The picture is rebuilt once per second of feed time, not once per animation frame.
  const pictureTime =
    source === "replay" ? Math.floor(currentTime / PICTURE_STEP_MS) * PICTURE_STEP_MS : currentTime;
  const scores = useMemo(
    () =>
      Object.fromEntries(
        sites.features.flatMap((f) =>
          f.properties.site_id !== undefined && f.properties.score !== undefined
            ? [[f.properties.site_id, f.properties.score] as const]
            : [],
        ),
      ),
    [sites],
  );
  const centres = useMemo(
    () =>
      Object.fromEntries(
        sites.features.flatMap((f) => {
          const c = siteCentre(f);
          return f.properties.site_id !== undefined && c
            ? [[f.properties.site_id, c] as const]
            : [];
        }),
      ),
    [sites],
  );
  const picture = useMemo(
    () => buildState(messages, pictureTime, replay?.nodes ?? [], scores, centres),
    [messages, pictureTime, replay, scores, centres],
  );
  const ticks = useMemo(() => {
    const first = new Set<string>();
    const alerts = new Set<string>();
    return [...(replay?.messages ?? [])]
      .sort((a, b) => Date.parse(a.t_utc) - Date.parse(b.t_utc))
      .flatMap((m) => {
        if (m.msg_type !== "track") return [];
        const out: { t: number; kind: "track" | "alert"; id: string }[] = [];
        if (!first.has(m.track_id)) {
          first.add(m.track_id);
          out.push({ t: Date.parse(m.t_utc), kind: "track", id: m.track_id });
        }
        if (alertLevel(m) === "Alert" && !alerts.has(m.track_id)) {
          alerts.add(m.track_id);
          out.push({ t: Date.parse(m.t_utc), kind: "alert", id: m.track_id });
        }
        return out;
      });
  }, [replay]);
  const seek = useCallback(
    (t: number) => {
      if (replay)
        setTime(
          Math.max(Date.parse(replay.meta.t_start), Math.min(Date.parse(replay.meta.t_end), t)),
        );
    },
    [replay],
  );
  return {
    source,
    setSource,
    liveAvailable: !!wsUrl,
    scenario,
    setScenario,
    replay,
    sites,
    settlements,
    space,
    zones,
    plan,
    scores,
    errors,
    loading,
    time: currentTime,
    pictureTime,
    playing,
    setPlaying,
    speed,
    setSpeed,
    seek,
    picture,
    ticks,
    connection,
  };
}
