import { useState, useEffect } from "react";
import { Play, Square, Pause, Upload, Info } from "lucide-react";
import { CameraSelect, Select } from "../components/Shared";
import Comparison from "../components/Comparison";
import { title, methods } from "../services/data";
import * as api from "../services/api";

function Controls({ m, mode, setMode }) {
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [file, setFile] = useState(null);
  const running = ["running", "starting"].includes(m.active?.state);
  async function run() {
    setBusy(true);
    setError("");
    try {
      if (running) await api.stop(m.active.session_id);
      else await api.start(m.camera, mode, file);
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
          disabled={busy || !!m.problem || !m.active || (!running && !m.camera.trim())}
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
  const [mode, setMode] = useState("auto"),
    [freeze, setFreeze] = useState(null),
    [err, setErr] = useState(""),
    [busy, setBusy] = useState(false);
  const running = m.active?.state === "running";
  const id = m.active?.session_id;
  useEffect(() => {
    setFreeze(null);
    setErr("");
  }, [id]);
  const frame = m.demo
    ? preview(m.active, mode)
    : freeze?.session_id === id && freeze
      ? freeze
      : m.active;
  async function pause() {
    if (freeze) {
      setFreeze(null);
      return;
    }
    setErr("");
    setBusy(true);
    const f = m.active;
    try {
      const base =
        "/api/frames/" + encodeURIComponent(f.session_id) + "/" + f.frame_id;
      await Promise.all(
        ["original", "enhanced"].map((view) => {
          const img = new Image();
          img.src = api.asset(base + "/" + view);
          return img.decode();
        }),
      );
      setFreeze({
        ...f,
        original_url: base + "/original",
        enhanced_url: base + "/enhanced",
      });
    } catch {
      setErr(
        "Matched snapshots unavailable. The frame may have expired or the server may not support snapshots.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <section className="card">
        <Controls m={m} mode={mode} setMode={setMode} />
        {m.cvOnly && (
          <div className="note"><Info />CV only · Fog classification and enhancement are active. AI object detection is unavailable.</div>
        )}
        {m.demo && (
          <div className="note">
            <Info />
            Demo stills with simulated counts. Manual modes apply to light and
            moderate fog. Switch to API mode to upload video.
          </div>
        )}
        {m.active?.ended && <p className="note">Session ended · Last processed frame</p>}
        <Comparison
          key={m.camera + id}
          frame={frame}
          controls
          stream={!m.demo && !freeze}
        />
        {!m.demo && running && (
          <div className="filters">
            <button className="btn" disabled={busy} onClick={pause}>
              {freeze ? <Play /> : <Pause />}
              {freeze ? "Resume" : "Pause on matched pair"}
            </button>
            {freeze
              ? "Paused on frame " + freeze.frame_id
              : "Pause to compare both views of the same frame."}
          </div>
        )}
        {err && <p role="alert">{err}</p>}
      </section>
      {(running || frame?.ended) && (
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
              ...(m.cvOnly ? { "Source frame": frame.frame_id, "Time (s)": (frame.source_ms / 1000).toFixed(2) } : {
              Original: frame.original_objects,
              Enhanced: frame.enhanced_objects,
              Consistent: frame.consistent_objects,
              Unverified: frame.unverified_objects,
              }),
            }).map(([name, value]) => (
              <div key={name}>
                <dt>{name}</dt>
                <dd>{value ?? "—"}</dd>
              </div>
            ))}
          </dl>
          {frame.objects?.map((o, i) => (
            <div className="row" key={i}>
              <span>{title(o.label)}</span>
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
