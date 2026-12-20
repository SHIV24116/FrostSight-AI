import { title, types } from "../services/data";
import { agreement, sourceTime } from "../services/session";

const quality = {
  underexposed: "Too dark to estimate fog",
  overexposed: "Too bright to estimate fog",
  blank_signal: "Nearly black image · Check camera",
  low_contrast: "Too little contrast to estimate fog",
  low_light: "Low light",
  uncertain_visibility: "Low classifier confidence",
};

export default function SessionMetrics({ frame: f, m }) {
  if (m.demo || !f?.totals?.count) return null;
  const t = f.totals;
  const review = f.review_objects?.length || 0;
  const state = f.ended ? "Session ended" : f.state === "offline" ? "Offline" : "Processing";
  const ai = m.cvOnly ? "CV only" : m.synthetic ? "Simulated" : f.state === "offline" ? "Offline"
    : f.fog_level === "unknown" ? "Detection paused" : f.objects.length ? "Objects detected"
    : review ? "Awaiting review" : "No objects detected";
  const delay = Math.max(0, (m.active?.source_ms ?? f.source_ms) - f.source_ms);
  return (
    <section className="card telemetry" aria-label="Session details">
      <div className="sourceLine">
        <strong>{f.source_name || f.camera_id}</strong>
        <span>{state} · {sourceTime(f.source_ms)}{f.duration_ms ? " / " + sourceTime(f.duration_ms) : ""}</span>
      </div>
      {!!f.duration_ms && <progress aria-label="Video progress" value={f.source_ms} max={f.duration_ms} />}
      <div className="readings">
        <span>Processing<b>{f.fps} FPS</b></span>
        <span>Visibility index<b>{f.visibility_score == null ? "—" : f.visibility_score + " / 100"}</b></span>
        <span>Fog model support<b>{f.confidence == null ? "—" : Math.round(100 * f.confidence) + "%"}</b></span>
        <span>{m.aiEnabled ? "YOLO · " + (f.ended ? "Last frame" : f.fog_level === "unknown" ? "Insufficient detail" : f.state === "offline" ? "Offline" : "Running") : "Engine"}<b>{ai}</b></span>
        {!m.cvOnly && <>
          <span>Frame agreement<b>{agreement(f.consistent_objects, f.unverified_objects)}</b></span>
          <span>Last 5 seconds<b>{agreement(t.recent_matched, t.recent_unverified)}</b></span>
          <span>For review<b>{review}</b></span>
        </>}
      </div>
      {quality[f.quality] && <p className="quality">{quality[f.quality]}</p>}
      {!f.ended && Object.entries(f.alert_states).map(([key, a]) => (
        <div className={"alertState " + a.state} key={key}>
          <b>{title(a.state)}</b> · {types[key]}
          {a.state === "pending" && <> · {sourceTime(a.elapsed_ms)} / {sourceTime(a.duration_ms)}
            <progress aria-label={types[key]} value={a.elapsed_ms} max={a.duration_ms} /></>}
          {a.state === "cooldown" && " · " + sourceTime(a.remaining_ms) + " remaining"}
        </div>
      ))}
      <details>
        <summary>Timing and measurement details · {delay} ms behind latest sample</summary>
        <p>{Object.entries(f.timings_ms).map(([key, ms]) => title(key) + " " + Math.round(ms) + " ms").join(" · ")}</p>
        <p>Visibility is a relative index from dense (0) to clear (100). Model support is the forest vote for the displayed label. Agreement measures matching between views and cannot establish accuracy.</p>
      </details>
    </section>
  );
}
