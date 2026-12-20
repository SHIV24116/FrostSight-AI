import {
  Camera,
  CloudFog,
  TriangleAlert,
  ScanLine,
  ArrowUpRight,
} from "lucide-react";
import { Link } from "react-router-dom";
import useFramePair from "../hooks/useFramePair";
import SessionMetrics from "../components/SessionMetrics";
import { agreement, sourceTime } from "../services/session";
import { summarize } from "../services/data";
import { CameraSelect } from "../components/Shared";
import Comparison from "../components/Comparison";
import { Recent } from "../components/Events";
import { Trends, Distribution } from "./Analytics";

function Spark({ index }) {
  const paths = [
    "0,27 12,22 24,24 36,12 48,16 60,9 72,12 84,5 96,6",
    "0,27 12,24 24,13 36,18 48,17 60,7 72,11 84,4 96,6",
    "0,28 12,25 24,25 36,9 48,21 60,18 72,23 84,11 96,9",
    "0,25 12,15 24,18 36,12 48,19 60,13 72,16 84,6 96,4",
  ];
  return (
    <svg className="spark" viewBox="0 0 96 36" aria-hidden="true">
      <defs>
        <linearGradient id={"s" + index} x1="0" y1="0" x2="0" y2="1">
          <stop stopColor="currentColor" stopOpacity=".32" />
          <stop offset="1" stopColor="currentColor" stopOpacity="0" />
        </linearGradient>
      </defs>
      <polygon
        points={paths[index] + " 96,36 0,36"}
        fill={"url(#s" + index + ")"}
      />
      <polyline
        points={paths[index]}
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinejoin="round"
      />
    </svg>
  );
}
export default function Overview({ m, show }) {
  const running = !m.demo && m.active?.state === "running";
  const { pair, error } = useFramePair(running ? m.active : null);
  const view = running ? pair : m.active;
  const measured = view?.frame_id != null;
  const session =
    m.demo || !measured
      ? m
      : {
          ...m,
          active: view,
          samples: m.samples.filter((s) => s.frame_id <= view.frame_id),
          sessionEvents: m.sessionEvents.filter(
            (e) => e.frame_id <= view.frame_id,
          ),
        };
  const s = summarize(m.demo ? m.cameras : measured ? [view] : []);
  const aggregate = summarize(session.samples);
  const stats = [
    [Camera, "Active cameras", m.cameras.length, "cyan"],
    [
      CloudFog,
      "Dense fog",
      m.demo
        ? s.dense
        : measured
          ? s.dense
            ? "Yes"
            : view.fog_level === "unknown"
              ? "—"
              : "No"
          : "—",
      "amber",
    ],
    [TriangleAlert, "Active alerts", m.demo || running ? s.alerts : 0, "high"],
    m.cvOnly
      ? [ScanLine, "Processing FPS", view?.fps ?? "—", "low"]
      : [
          ScanLine,
          "Detection consistency",
          m.demo ? s.consistency : view?.totals?.count ? agreement(view.totals.matched, view.totals.unverified) : aggregate.consistency,
          "low",
        ],
  ];
  return (
    <>
      <div className="stats">
        {stats.map(([Icon, name, value, color], i) => (
          <div className={"card stat " + color} key={name}>
            <div>
              <span className="square">
                <Icon />
              </span>
              {name}
            </div>
            <div>
              <b>{value}</b>
              {m.demo && <Spark index={i} />}
            </div>
          </div>
        ))}
      </div>
      {!m.demo && measured && (
        <div className="note">
          {view.ended ? "Session ended · Last frame" : "Frame"} {view.frame_id}{" "}
          · {sourceTime(view.source_ms)}
          {m.aiEnabled && (
            <>
              {" "}
              · Original {view.original_objects} · Enhanced{" "}
              {view.enhanced_objects} · Matched {view.consistent_objects} ·
              Unverified {view.unverified_objects} · Review{" "}
              {view.review_objects?.length ?? 0} · Consistency across{" "}
              {view.totals?.count ?? session.samples.length} frames
            </>
          )}
        </div>
      )}
      {measured &&
        ["low_light", "uncertain_visibility"].includes(view.warning) && (
          <p className="note">
            {view.warning === "low_light"
              ? "Low light"
              : "Low classifier confidence"}{" "}
            · Rain, glare and snow can affect the visibility estimate.
          </p>
        )}
      {!m.demo && !measured && (running || m.active?.state === "starting") && <p className="note">Preparing the first frame and detection results...</p>}
      <SessionMetrics frame={view} m={m} />
      {running && error && <p role="alert">{error}</p>}
      <div className="columns">
        <section className="card preview">
          <div className="row">
            <h2>Camera preview</h2>
            <CameraSelect m={m} />
          </div>
          <Comparison
            frame={
              running && !view
                ? { state: "starting", message: "Loading matched frames…" }
                : view
            }
            showBoxes={m.aiEnabled}
            compact
          />
          <Link to="/live" className="text-link preview-link">
            Open monitor <ArrowUpRight size={16} />
          </Link>
        </section>
        <Recent m={session} show={show} />
      </div>
      <div className="columns">
        <Trends m={session} />
        <Distribution m={session} />
      </div>
    </>
  );
}
