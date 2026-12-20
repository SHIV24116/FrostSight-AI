import { useState, useRef, useEffect } from "react";
import {
  ChevronsLeftRight,
  Maximize,
  Minimize,
  ScanLine,
  Download,
  Columns2,
  SplitSquareHorizontal,
  Sparkles,
} from "lucide-react";
import { asset, origin } from "../services/api";
import { methods, title } from "../services/data";
import { Empty, Fog } from "./Shared";

const tint = {
  consistent: "#44ffad",
  persistent: "#ffe070",
  unstable: "#ff9f43",
  insufficient_visibility: "#ff647a",
};
function Boxes({ frame, view }) {
  return (
    <svg className="boxes" viewBox="0 0 640 360">
      {frame.objects?.map((obj, i) => {
        if (!obj[view]) return null;
        const {
          box: [x, y, r, b],
          confidence,
        } = obj[view];
        const label =
          obj.label +
          (obj.track_id != null ? " #" + obj.track_id : "") +
          " " +
          Math.round(100 * confidence) +
          "%";
        const color = obj.review_reason
          ? "#b4a2ff"
          : tint[
              frame.fog_level === "unknown"
                ? "insufficient_visibility"
                : obj.status
            ];
        return (
          <g key={i}>
            <rect
              x={x}
              y={y}
              width={r - x}
              height={b - y}
              stroke={color}
              strokeWidth="2"
              fill="none"
            />
            <rect
              x={x}
              y={Math.max(0, y - 17)}
              width={label.length * 7 + 6}
              height="17"
              fill={color}
            />
            <text
              x={x + 3}
              y={Math.max(13, y - 4)}
              fontSize="12"
              fill="#051222"
            >
              {label}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
export default function Comparison({
  frame,
  stream = false,
  controls = false,
  compact = false,
  overlay = "both",
  showBoxes = false,
}) {
  const [split, setSplit] = useState(50),
    [side, setSide] = useState(false),
    [boxes, setBoxes] = useState(showBoxes);
  const [broken, setBroken] = useState(false),
    [full, setFull] = useState(false),
    [err, setErr] = useState("");
  const el = useRef(null),
    images = useRef({});
  useEffect(() => {
    const fn = () => setFull(document.fullscreenElement === el.current);
    document.addEventListener("fullscreenchange", fn);
    return () => document.removeEventListener("fullscreenchange", fn);
  }, []);
  useEffect(() => {
    setBroken(false);
    setErr("");
  }, [frame?.original_url, frame?.enhanced_url, stream]);
  if (frame?.ended) stream = false;
  if (!frame || (frame.state && frame.state !== "running" && !frame.ended))
    return (
      <Empty>
        {frame?.message || "Start a camera session to preview footage."}
      </Empty>
    );
  function save() {
    try {
      const canvas = document.createElement("canvas");
      canvas.width = 1280;
      canvas.height = 360;
      const ctx = canvas.getContext("2d");
      for (const [i, k] of ["original", "enhanced"].entries()) {
        if (!images.current[k]?.naturalWidth) throw Error();
        ctx.drawImage(images.current[k], 640 * i, 0, 640, 360);
      }
      const a = document.createElement("a");
      a.href = canvas.toDataURL();
      a.download = frame.camera_id + "-" + (frame.frame_id ?? "demo") + ".png";
      a.click();
    } catch {
      setErr(
        "Snapshot unavailable. Check image access or retry after loading.",
      );
    }
  }
  function panel(view) {
    const src = stream
      ? origin + "/api/stream/" + view
      : frame.n
        ? frame[view + "_url"]
        : asset(frame[view + "_url"]);
    return (
      <div
        className={"picture " + view}
        style={
          !side && view === "original"
            ? { clipPath: "inset(0 " + (100 - split) + "% 0 0)" }
            : {}
        }
      >
        {src ? (
          <img
            ref={(node) => {
              images.current[view] = node;
            }}
            alt={view + " view"}
            src={src}
            onError={() => setBroken(true)}
          />
        ) : (
          <Empty>Snapshot unavailable</Empty>
        )}
        {boxes && (overlay === "both" || overlay === view) && !stream && <Boxes frame={frame} view={view} />}
        <span className="tag">
          {view === "enhanced" && <Sparkles size={13} />}
          {title(view)}
        </span>
      </div>
    );
  }
  return (
    <div className={"comparison " + (compact ? "compact" : "")} ref={el}>
      {broken ? (
        <Empty>
          Image unavailable. Refresh the source or request a newer frame.
        </Empty>
      ) : (
        <div className={"stage " + (side ? "side" : "")}>
          {panel("original")}
          {panel("enhanced")}
          {!side && (
            <>
              <span className="divider" style={{ left: split + "%" }}>
                <ChevronsLeftRight />
              </span>
              <input
                className="drag"
                aria-label="Original image percentage"
                type="range"
                value={split}
                onChange={(e) => setSplit(+e.target.value)}
              />
            </>
          )}
        </div>
      )}
      <div className="strip">
        <Fog level={frame.fog_level} />
        <span className="method">{methods[frame.method] || frame.method}</span>
        <div className="actions">
          {controls && !stream && (showBoxes || !!frame.objects?.length) && (
            <button
              className="icon"
              aria-pressed={boxes}
              title="Detection boxes"
              onClick={() => setBoxes(!boxes)}
            >
              <ScanLine />
            </button>
          )}
          {controls && !stream && (
            <button className="icon" title="Save snapshot pair" onClick={save}>
              <Download />
            </button>
          )}
          <button
            className="icon"
            title={side ? "Comparison slider" : "Side by side"}
            onClick={() => setSide(!side)}
          >
            {side ? <SplitSquareHorizontal /> : <Columns2 />}
          </button>
          <button
            className="icon"
            title={full ? "Exit fullscreen" : "Fullscreen"}
            onClick={async () => {
              try {
                if (full) await document.exitFullscreen();
                else await el.current.requestFullscreen();
              } catch {
                setErr("Fullscreen is unavailable in this browser.");
              }
            }}
          >
            {full ? <Minimize /> : <Maximize />}
          </button>
        </div>
      </div>
      {err && <p role="alert">{err}</p>}
    </div>
  );
}
