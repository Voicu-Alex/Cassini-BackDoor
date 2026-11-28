import { useEffect, useRef, useState } from "react";
import { LANDING_FACTS } from "@/lib/landingFacts";
import { createFileRoute, Link } from "@tanstack/react-router";
import { ArrowDown, ArrowRight, Radar } from "lucide-react";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "Project Icarus" },
      {
        name: "description",
        content:
          "Project Icarus (Icarus Alert): small microphones around ports, refineries and power stations listen for attack drones and warn the people on site while there is still time to take shelter.",
      },
      { property: "og:title", content: "Project Icarus" },
      {
        property: "og:description",
        content: "We hear the drone before it reaches you.",
      },
      { property: "og:type", content: "website" },
      { property: "og:url", content: "https://icarusalert.com/" },
      { property: "og:site_name", content: "Project Icarus" },
    ],
    links: [{ rel: "canonical", href: "https://icarusalert.com/" }],
    // Tells search engines the site's name and that "Icarus Alert" means this site.
    scripts: [
      {
        type: "application/ld+json",
        children: JSON.stringify({
          "@context": "https://schema.org",
          "@type": "WebSite",
          name: "Project Icarus",
          alternateName: ["Icarus Alert", "icarusalert.com"],
          url: "https://icarusalert.com/",
          description: "Drone early warning for critical sites in Dobrogea, Romania.",
        }),
      },
    ],
  }),
  component: Landing,
});

const steps = [
  {
    name: "Hear",
    text: "Small microphones stand around ports, refineries and power stations. An attack drone is loud: they pick up its engine from more than two kilometres away.",
  },
  {
    name: "Follow",
    text: "Several microphones hearing the same drone tell us where it is, how fast it flies and which site it is heading for. Its sound also tells us what it is: a Shahed-type attack drone or a Gerbera-type decoy.",
  },
  {
    name: "Warn",
    text: "The people on duty at that site get a notification on their phone and see it on a map, with the time left and what to do: take shelter, stop fuel transfers, call for help.",
  },
];

// Every figure comes from the files the console plays (checked by landingFacts.test.ts);
// nothing here was measured in the field.
const F = LANDING_FACTS;
const facts = [
  {
    figure: `${F.sites}`,
    text: "critical sites in Dobrogea, ranked by how much their loss would hurt.",
  },
  {
    figure: `${F.sensors}`,
    text: `microphone positions planned around the most important of them: ${F.landSensors} on land, ${F.seaSensors} on buoys and platforms at sea.`,
  },
  {
    figure: `${F.tulceaAlertLead_s} s`,
    text: "from the alert to the impact in our simulated attack over the Danube at Tulcea.",
  },
  {
    figure: `${F.constantaAlertLead_s} s`,
    text: `when the drone comes in over the sea at Constanța and buoys at the anchorage hear it 12 km out; ${F.midiaAlertLead_s} s at Midia. From two of the five directions we tried, the buoys miss it and the drone is first tracked under 30 s before impact; this is the gap we are working on.`,
  },
];

// The idea in one loop: a drone flies at a port, the microphones hear it one after another,
// and the port is warned before it arrives. A drawing, not data.
const MICS = [
  { x: 350, y: 140 },
  { x: 240, y: 155 },
  { x: 228, y: 255 },
];
// The EU emblem: twelve five-pointed stars on a circle a third of the flag's height.
function EuFlag({ framed = false }: { framed?: boolean }) {
  const star = (cx: number, cy: number, r: number) =>
    Array.from({ length: 10 }, (_, i) => {
      const a = (Math.PI / 5) * i - Math.PI / 2;
      const k = i % 2 ? r * 0.382 : r;
      return `${(cx + k * Math.cos(a)).toFixed(2)},${(cy + k * Math.sin(a)).toFixed(2)}`;
    }).join(" ");
  return (
    <svg className="eu-flag" viewBox="0 0 90 60" aria-hidden="true">
      <rect
        x="1"
        y="1"
        width="88"
        height="58"
        fill={framed ? "none" : "#003399"}
        stroke="#fff"
        strokeWidth="2"
      />
      {Array.from({ length: 12 }, (_, i) => {
        const a = (Math.PI / 6) * i;
        return (
          <polygon
            key={i}
            points={star(45 + 20 * Math.sin(a), 30 - 20 * Math.cos(a), 3.4)}
            fill={framed ? "#fff" : "#ffcc00"}
          />
        );
      })}
    </svg>
  );
}

// Backdrop of the last page, drawn after the CASSINI hackathon banner: vector, so it stays
// sharp on any screen, with the shapes kept to the edges and the middle left free.
function CassiniBackdrop() {
  const plus = Array.from({ length: 16 }, (_, i) => {
    const row = Math.floor(i / 4);
    return { x: 370 + (i % 4) * 46 + (row % 2) * 23, y: 36 + row * 40 };
  });
  return (
    <div className="cassini-backdrop" aria-hidden="true">
      <svg className="cb-field" viewBox="0 0 1600 900" preserveAspectRatio="xMidYMid slice">
        <g fill="none" stroke="#fff" strokeWidth="1" strokeDasharray="2 14" opacity="0.28">
          <path d="M0 330 L1600 120 M260 900 L900 0 M1100 900 L1600 520 M0 560 L700 900" />
        </g>
        <g className="cassini-digits" fill="#fff" opacity="0.3">
          <text x="268" y="238" transform="rotate(-18 268 238)">
            8871
          </text>
          <text x="1346" y="476" transform="rotate(-18 1346 476)">
            8215
          </text>
          <text x="1538" y="520" transform="rotate(-18 1538 520)">
            7760
          </text>
          <text x="480" y="852" transform="rotate(-18 480 852)">
            2082
          </text>
        </g>
      </svg>
      <svg className="cb-corner cb-tl" viewBox="0 0 600 240">
        <g fill="none" strokeLinecap="round">
          <g stroke="#4fb3ad" strokeWidth="4">
            {plus.map((c) => (
              <path key={`${c.x}-${c.y}`} d={`M${c.x - 9} ${c.y}h18M${c.x} ${c.y - 9}v18`} />
            ))}
          </g>
          <g stroke="#8c7be0" strokeWidth="2">
            <ellipse cx="128" cy="108" rx="34" ry="16" transform="rotate(-24 128 108)" />
            <ellipse cx="150" cy="158" rx="34" ry="16" transform="rotate(-24 150 158)" />
            <path d="M97 122 L119 172 M159 94 L181 144" />
          </g>
        </g>
      </svg>
      <svg className="cb-corner cb-tr" viewBox="0 0 800 400">
        <g fill="none" strokeLinecap="round">
          <g stroke="#e0559a" strokeWidth="2.5">
            {[70, 96, 122, 148, 174].map((r) => (
              <circle key={r} cx="330" cy="40" r={r} />
            ))}
          </g>
          <path
            d="M35 -10 C 35 110, 100 190, 290 200 S 700 230, 840 330"
            stroke="#8c7be0"
            strokeWidth="1.5"
          />
          <path d="M255 62 L405 14" stroke="#fff" strokeWidth="28" />
          <path d="M585 296 L840 196" stroke="#f0609e" strokeWidth="13" />
        </g>
      </svg>
      <svg className="cb-corner cb-bl" viewBox="0 0 440 240">
        <g fill="none" strokeLinecap="round">
          <path d="M-60 240 L400 56" stroke="#4f8fe8" strokeWidth="50" />
          <path d="M186 82 L318 30" stroke="#4fd6b8" strokeWidth="13" />
          <path d="M-10 102 L92 62" stroke="#f0609e" strokeWidth="6" />
        </g>
      </svg>
      <svg className="cb-corner cb-br" viewBox="0 0 200 310">
        <g fill="none" stroke="#4fd6b8" strokeLinecap="round" strokeLinejoin="round">
          <g strokeWidth="2">
            <path d="M60 30 L120 2 L172 40 L112 70 Z" />
            <path d="M60 30 L68 96 L118 136 L112 70 M118 136 L176 104 L172 40" />
          </g>
          <path d="M20 320 L230 230" strokeWidth="15" />
        </g>
      </svg>
      <div className="eu-mark eu-programme">
        <EuFlag />
        <span>
          Programme of the
          <br />
          European Union
        </span>
      </div>
      <div className="eu-hashtag">#EUSpace</div>
      <div className="eu-mark eu-cassini">
        <EuFlag framed />
        <span>CASSINI</span>
      </div>
    </div>
  );
}

function HearingScene() {
  return (
    <svg
      className="scene"
      viewBox="0 0 440 400"
      role="img"
      aria-label="A drone flies towards a port. Three microphones hear it one after another, and the port is warned before the drone arrives."
    >
      <line className="scene-path" x1="420" y1="30" x2="110" y2="320" />
      <circle className="scene-zone" cx="110" cy="320" r="72" />
      <rect className="scene-site" x="92" y="302" width="36" height="36" rx="5" />
      <text className="scene-label" x="110" y="372" textAnchor="middle">
        Port
      </text>
      <g className="scene-warning">
        <rect x="26" y="212" width="168" height="34" rx="6" />
        <text x="110" y="234" textAnchor="middle">
          Warning sent
        </text>
      </g>
      {MICS.map((m, i) => (
        <g key={i} className={`scene-mic mic-${i + 1}`}>
          <circle className="scene-ring" cx={m.x} cy={m.y} r="10" />
          <circle className="scene-ring late" cx={m.x} cy={m.y} r="10" />
          <circle className="scene-dot" cx={m.x} cy={m.y} r="7" />
        </g>
      ))}
      <g className="scene-drone">
        <path d="M0 -11 L9 10 L0 5 L-9 10 Z" transform="rotate(227)" />
      </g>
    </svg>
  );
}

const PAGES = [
  { id: "idea", label: "The idea", tone: "dark" },
  { id: "map", label: "The live map", tone: "light" },
  { id: "how", label: "How it works", tone: "dark" },
  { id: "today", label: "Where we are today", tone: "light" },
  { id: "space", label: "European space systems", tone: "dark" },
] as const;

// Full-screen pages that snap one at a time; the dots on the right show where you are.
function Landing() {
  const scroller = useRef<HTMLDivElement>(null);
  const [active, setActive] = useState(0);
  useEffect(() => {
    const root = scroller.current;
    if (!root) return;
    const pages = [...root.querySelectorAll<HTMLElement>(".page")];
    const observer = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (!e.isIntersecting) continue;
          e.target.classList.add("is-visible");
          setActive(pages.indexOf(e.target as HTMLElement));
        }
      },
      { root, threshold: 0.55 },
    );
    pages.forEach((p) => observer.observe(p));

    // One wheel gesture or key press moves exactly one page. Touch keeps native snapping.
    const paged = window.matchMedia(
      "(min-width: 821px) and (min-height: 620px), (min-width: 700px) and (min-height: 900px)",
    );
    let lockedUntil = 0;
    const touchPagedNow = () => root.classList.contains("touch-paged") && !paged.matches;
    const step = (dir: number) => {
      const now = performance.now();
      if (now < lockedUntil) return;
      const here = Math.round(root.scrollTop / root.clientHeight);
      const next = Math.max(0, Math.min(pages.length - 1, here + dir));
      if (next === here) return;
      lockedUntil = now + (dir && touchPagedNow() ? 450 : 850);
      pages[next]?.scrollIntoView({ behavior: "smooth", block: "start" });
    };
    const onWheel = (e: WheelEvent) => {
      if (!paged.matches || e.ctrlKey) return;
      e.preventDefault();
      if (Math.abs(e.deltaY) >= 8) step(e.deltaY > 0 ? 1 : -1);
    };
    const onKey = (e: KeyboardEvent) => {
      if (!paged.matches) return;
      const dir = ["ArrowDown", "PageDown", " "].includes(e.key)
        ? 1
        : ["ArrowUp", "PageUp"].includes(e.key)
          ? -1
          : 0;
      if (!dir) return;
      e.preventDefault();
      step(dir);
    };
    // Touch: when every page fits the screen, one swipe moves exactly one page, however
    // short or slow the gesture. On a screen too small for that, the browser scrolls freely.
    let touchPaged = false;
    const measure = () => {
      touchPaged = pages.every((p) => p.offsetHeight <= root.clientHeight + 2);
      root.classList.toggle("touch-paged", touchPaged);
      root.classList.toggle("free-scroll", !touchPaged);
    };
    measure();
    let startY: number | null = null;
    const onTouchStart = (e: TouchEvent) => {
      startY = e.touches.length === 1 ? (e.touches[0]?.clientY ?? null) : null;
    };
    const onTouchMove = (e: TouchEvent) => {
      if (touchPaged && startY !== null && e.cancelable) e.preventDefault();
    };
    const onTouchEnd = (e: TouchEvent) => {
      const endY = e.changedTouches[0]?.clientY;
      if (touchPaged && startY !== null && endY !== undefined && Math.abs(startY - endY) > 28)
        step(startY > endY ? 1 : -1);
      startY = null;
    };
    root.addEventListener("wheel", onWheel, { passive: false });
    root.addEventListener("touchstart", onTouchStart, { passive: true });
    root.addEventListener("touchmove", onTouchMove, { passive: false });
    root.addEventListener("touchend", onTouchEnd);
    window.addEventListener("keydown", onKey);
    window.addEventListener("resize", measure);
    return () => {
      observer.disconnect();
      root.removeEventListener("wheel", onWheel);
      root.removeEventListener("touchstart", onTouchStart);
      root.removeEventListener("touchmove", onTouchMove);
      root.removeEventListener("touchend", onTouchEnd);
      window.removeEventListener("resize", measure);
      window.removeEventListener("keydown", onKey);
    };
  }, []);
  const go = (i: number) =>
    scroller.current
      ?.querySelectorAll(".page")
      [i]?.scrollIntoView({ behavior: "smooth", block: "start" });
  return (
    <div className="landing" ref={scroller} data-tone={PAGES[active]?.tone}>
      <nav className="page-dots" aria-label="Pages">
        {PAGES.map((p, i) => (
          <button
            key={p.id}
            type="button"
            className={i === active ? "on" : ""}
            aria-label={p.label}
            aria-current={i === active ? "true" : undefined}
            title={p.label}
            onClick={() => go(i)}
          />
        ))}
      </nav>

      <section className="page page-idea is-visible">
        <div className="page-inner">
          <div className="landing-brand">
            <span className="brand-mark">
              <Radar size={22} strokeWidth={1.4} />
            </span>
            Project Icarus
          </div>
          <div className="hero-top">
            <div className="hero-copy">
              <h1>We hear the drone before it reaches you.</h1>
              <p>
                Small microphones around ports, refineries and power stations listen for attack
                drones, and warn the people on site while there is still time to take shelter.
              </p>
            </div>
            <HearingScene />
          </div>
          <button type="button" className="scroll-cue" onClick={() => go(1)}>
            Scroll
            <ArrowDown size={16} />
          </button>
        </div>
      </section>

      <section className="page page-map" aria-labelledby="map-title">
        <div className="page-inner">
          <div className="map-head">
            <h2 id="map-title">Watch an attack on the map</h2>
            <p>
              Simulated drone attacks on Tulcea, Constanța and Midia, as the person on duty would
              see them.
            </p>
          </div>
          <Link to="/console" className="hero-shot" aria-label="Open the live map">
            <img
              src="/landing/console.webp"
              width={1600}
              height={900}
              alt="The Project Icarus console: a map of Tulcea with an armed drone inside a port's protection zone, a red alert naming the port, and the actions to take."
            />
            <span className="hero-shot-cue">
              Open the live map
              <ArrowRight size={18} />
            </span>
          </Link>
        </div>
      </section>

      <section className="page page-how" aria-labelledby="how-title">
        <div className="page-inner">
          <h2 id="how-title">How it works</h2>
          <ol className="steps">
            {steps.map((s) => (
              <li key={s.name}>
                <h3>{s.name}</h3>
                <p>{s.text}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section className="page page-today" aria-labelledby="today-title">
        <div className="page-inner today">
          <div className="today-head">
            <h2 id="today-title">Where we are today</h2>
            <p>
              A working prototype on simulated attacks. Nothing here was measured in the field yet.
            </p>
          </div>
          <dl className="facts">
            {facts.map((f) => (
              <div key={f.figure}>
                <dt>{f.figure}</dt>
                <dd>{f.text}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      <section className="page page-space" aria-labelledby="space-title">
        <CassiniBackdrop />
        <div className="page-inner">
          <h2 id="space-title">Built on European space systems</h2>
          <div className="space-grid">
            <p>
              <strong>Copernicus</strong> gives us the terrain that decides where a microphone can
              hear from, and the radar images of the Black Sea we watch for vessels.
            </p>
            <p>
              <strong>Galileo</strong> gives every microphone the same precise clock. Without it,
              several microphones could not agree on where a sound came from.
            </p>
            <p>
              <strong>Kinéis</strong> satellites carry each microphone's short message out from
              places with no mobile signal, or where the signal is jammed.
            </p>
          </div>
          <footer className="landing-foot">
            <span>Project Icarus · CASSINI Hackathon Romania, November 2026</span>
            <span>Everything shown is simulated. Not for operational use.</span>
          </footer>
        </div>
      </section>
    </div>
  );
}
