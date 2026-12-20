import { useState, useEffect } from "react";
import { Play, Square, Pause, Upload, Info } from "lucide-react";
import { CameraSelect, Select } from "../components/Shared";
import SessionMetrics from "../components/SessionMetrics";
import Comparison from "../components/Comparison";
import { title, methods } from "../services/data";
import useFramePair from "../hooks/useFramePair";
import * as api from "../services/api";

function Controls({ m, mode, setMode }) {
  const [adaptive, setAdaptive] = useState(false);
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [file, setFile] = useState(null);
  const running = ["running", "starting"].includes(m.active?.state);
  async function run() {
    setBusy(true);
    setError("");
    try {
      if (running) await api.stop(m.active.session_id);
      else await api.start(m.camera, mode, file, !!file && adaptive);
      m.refresh();
    } catch (e) {
      setError(api.errorText(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="filters">
      {m.demo ? (
        <CameraSelect m={m} />
      ) : running ? (
        <strong>{m.active.camera_id}</strong>
      ) : (
        <>
          <input
            className="input"
            value={m.camera}
            aria-label="Camera ID"
            onChange={(e) => m.setCamera(e.target.value)}
          />
          <label className="btn upload">
            <Upload />
            {file?.name || "Choose video"}
            <input
              type="file"
              accept="video/*"
              onChange={(e) => {
                setFile(e.target.files[0]);
                setError("");
              }}
            />
          </label>
          {file && <label title="Skip up to two samples if playback falls behind. Brief objects can be missed.">
            <input type="checkbox" checked={adaptive} onChange={e => setAdaptive(e.target.checked)} /> Adaptive sampling (may skip frames)
          </label>}
          {file && (
            <button className="text-link" onClick={() => setFile(null)}>
              Use webcam
            </button>
          )}
        </>
      )}
      {(m.demo || !running) && (
        <Select name="Enhancement mode" value={mode} onChange={setMode}>
          <option value="auto">Auto enhancement</option>
          <option value="none">Original only</option>
          <option value="clahe">CLAHE</option>
          <option value="dcp">Dark Channel Prior</option>
        </Select>
      )}
      {!m.demo && (
        <button
          className="btn primary"
          disabled={
            busy || !!m.problem || !m.active || (!running && !m.camera.trim())
          }
          onClick={run}
        >
          {running ? <Square /> : <Play />}
          {busy
            ? "Working…"
            : running
              ? "Stop session"
              : file
                ? "Upload and start"
                : "Start camera"}
        </button>
      )}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
function preview(c, mode) {
  const method =
    mode !== "auto" && ["moderate", "light"].includes(c.fog_level)
      ? mode
      : c.method;
  return { ...c, method, enhanced_url: "/demo/" + c.n + "-" + method + ".jpg" };
}
export default function LiveMonitoring({ m }) {
  const [mode, setMode] = useState("auto");
  const [overlay, setOverlay] = useState("both");
  const [review, setReview] = useState(false);
  const [freeze, setFreeze] = useState(null);
  const running = !m.demo && m.active?.state === "running";
  const id = m.active?.session_id;
  const { pair, error } = useFramePair(running ? m.active : null);
  useEffect(() => {
    setFreeze(null);
  }, [id, running]);
  const paused = running && freeze?.session_id === id && freeze;
  const frame = m.demo
    ? preview(m.active, mode)
    : running
      ? paused || pair
      : m.active;
  return (
    <>
      <section className="card">
        <Controls m={m} mode={mode} setMode={setMode} />
        {m.cvOnly && (
          <div className="note">
            <Info />
            CV only · Fog classification and enhancement are active. AI object
            detection is unavailable.
          </div>
        )}
        {m.demo && (
          <div className="note">
            <Info />
            Demo stills with simulated counts. Manual modes apply to light and
            moderate fog. {m.demoOnly ? "Video uploads require the local app." : "Switch to API mode to upload video."}
          </div>
        )}
        {m.active?.ended && (
          <p className="note">Session ended · Last processed frame</p>
        )}
        {m.aiEnabled && (
          <div className="note">
            <Info />
            CV + AI · Green indicates agreement. Amber marks persistent
            enhanced-only detections. Orange marks other unmatched detections.
            Purple marks candidates for review.
          </div>
        )}
        {m.aiEnabled && frame && (
          <label className="note">
            <input
              type="checkbox"
              checked={review}
              onChange={(e) => setReview(e.target.checked)}
            />
            Show review candidates ({frame.review_objects?.length ?? 0}) ·
            Excluded from counts
          </label>
        )}
        {m.aiEnabled && frame?.frame_id != null && (
          <div className="filters">
            <Select name="Detection overlays" value={overlay} onChange={setOverlay}>
              <option value="both">Both views</option>
              <option value="original">Original boxes only</option>
              <option value="enhanced">Enhanced boxes only</option>
            </Select>
          </div>
        )}
        <Comparison
          overlay={overlay}
          key={m.camera + id}
          frame={
            running && !frame
              ? { state: "starting", message: "Loading matched frames…" }
              : review && frame
                ? {
                    ...frame,
                    objects: [
                      ...(frame.objects || []),
                      ...(frame.review_objects || []),
                    ],
                  }
                : frame
          }
          controls
          showBoxes={m.aiEnabled}
        />
        {!m.demo && running && (
          <div className="filters">
            <button
              className="btn"
              disabled={!frame}
              onClick={() => setFreeze(paused ? null : frame)}
            >
              {paused ? <Play /> : <Pause />}
              {paused ? "Resume" : "Pause on matched pair"}
            </button>
            {paused
              ? "Paused on frame " + freeze.frame_id
              : "Matched original and enhanced frames"}
          </div>
        )}
        {running && !paused && error && <p role="alert">{error}</p>}
      </section>
      <SessionMetrics frame={frame} m={m} />
      {frame && (m.demo || running || frame.ended) && (
        <section className="card">
          <div className="row">
            <h2>Frame metrics</h2>
            {frame.warning && (
              <span className="pill medium">{title(frame.warning)}</span>
            )}
          </div>
          <dl>
            {Object.entries({
              Method: methods[frame.method],
              FPS: frame.fps,
              ...(m.cvOnly
                ? {
                    "Source frame": frame.frame_id,
                    "Time (s)": (frame.source_ms / 1000).toFixed(2),
                  }
                : {
                    Original: frame.original_objects,
                    Enhanced: frame.enhanced_objects,
                    Consistent: frame.consistent_objects,
                    Unverified: frame.unverified_objects,
                    ...(m.aiEnabled && {
                      "For review": frame.review_objects?.length ?? 0,
                    }),
                  }),
            }).map(([name, value]) => (
              <div key={name}>
                <dt>{name}</dt>
                <dd>{value ?? "—"}</dd>
              </div>
            ))}
          </dl>
          {review &&
            frame.review_objects?.map((o, i) => (
              <div className="row" key={"review-" + i}>
                <span>{title(o.label)}</span>
                <span>{title(o.review_reason)}</span>
                <span>Review</span>
              </div>
            ))}
          {frame.objects?.map((o, i) => (
            <div className="row" key={i}>
              <span>
                {title(o.label)}
                {o.track_id != null && " #" + o.track_id}
              </span>
              <span>
                {["original", "enhanced"]
                  .map((v) =>
                    o[v] ? Math.round(o[v].confidence * 100) + "%" : "—",
                  )
                  .join(" → ")}
              </span>
              <span>
                {title(
                  frame.fog_level === "unknown"
                    ? "insufficient_visibility"
                    : o.status,
                )}
              </span>
            </div>
          ))}
        </section>
      )}
    </>
  );
}
