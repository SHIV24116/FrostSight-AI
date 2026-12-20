import { useState, useEffect } from "react";
import { Routes, Route, Link } from "react-router-dom";
import Sidebar from "./components/Sidebar";
import Navbar from "./components/Navbar";
import { Modal } from "./components/Shared";
import { Recent, Details } from "./components/Events";
import Overview from "./pages/Overview";
import LiveMonitoring from "./pages/LiveMonitoring";
import EventHistory from "./pages/EventHistory";
import Analytics from "./pages/Analytics";
import useMonitor from "./hooks/useMonitor";

export default function App({ demoOnly = false }) {
  const m = useMonitor(demoOnly);
  const [open, setOpen] = useState(false),
    [small, setSmall] = useState(false),
    [dialog, show] = useState(null);
  const close = () => show(null);
  useEffect(() => {
    const esc = (e) => {
      if (e.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, []);
  return (
    <div className={"shell " + (small ? "slim" : "")}>
      <Sidebar
        show={show}
        open={open}
        close={() => setOpen(false)}
        small={small}
        toggle={() => setSmall(!small)}
      />
      <main>
        <Navbar m={m} open={() => setOpen(true)} show={show} />
        <div className="workspace" key={String(m.demo)}>
          {m.problem && (
            <div className="notice" role="alert">
              {m.problem}
              <button className="btn" onClick={m.refresh}>
                Retry
              </button>
            </div>
          )}
          {m.sampleError && <p role="alert">{m.sampleError}</p>}
          <Routes>
            <Route path="/" element={<Overview m={m} show={show} />} />
            <Route path="/live" element={<LiveMonitoring m={m} />} />
            <Route
              path="/events"
              element={<EventHistory m={m} show={show} />}
            />
            <Route path="/analytics" element={<Analytics m={m} />} />
            <Route
              path="*"
              element={
                <section>
                  <h2>Page not found</h2>
                  <Link className="text-link" to="/">
                    Return to overview
                  </Link>
                </section>
              }
            />
          </Routes>
          <footer>
            {m.demo
              ? "Demo · Sample imagery and simulated metrics"
              : m.cvOnly
                ? "CV only · AI unavailable"
                : "API · One active camera per session"}
            <a href="/demo/credits.txt" target="_blank" rel="noreferrer">
              Image credits
            </a>
          </footer>
        </div>
      </main>
      {dialog === "settings" && (
        <Modal name="Settings" close={close}>
          <h3>Data source</h3>
          <p>
            Demo mode uses local road photographs, simulated detections and
            events. {demoOnly ? "Video processing is available in the local app." : "API mode connects to your FastAPI backend."}
          </p>
          {demoOnly ? null : !m.demo && ["running", "starting"].includes(m.active?.state) ? (
            <p>
              Stop the active session in Live Monitoring before switching
              sources.
            </p>
          ) : (
            <button
              className="btn primary"
              onClick={() => {
                m.switchMode();
                close();
              }}
            >
              Switch to {m.demo ? "API" : "demo"} mode
            </button>
          )}
        </Modal>
      )}
      {dialog === "guide" && (
        <Modal name="Quick guide" close={close}>
          <h3>Compare footage</h3>
          <p>
            Drag the vertical handle or use the arrow keys. Choose side by side
            to see both images in full.
          </p>
          <h3>{demoOnly ? "Explore the demo" : "Monitor a camera"}</h3>
          <p>
            {demoOnly
              ? "Open Live Monitoring to switch between sample cameras and enhancement methods."
              : "In Settings, switch to API mode. In Live Monitoring, enter a configured camera ID or choose a video. Pause to compare matched frames and save a snapshot."}
          </p>
          <h3>Interpret detections</h3>
          <p>
            Green indicates agreement across both views. Yellow means persistent
            enhanced-only evidence, orange means unstable and red means
            insufficient visibility. Verify uncertain objects against the
            original.
          </p>
          <h3>Review alerts</h3>
          <p>
            Open an event to inspect its snapshots. Sent means the notification
            service accepted the request.
          </p>
        </Modal>
      )}
      {dialog === "alerts" && (
        <Modal name="Notifications" close={close}>
          <Recent m={m} show={show} close={close} />
        </Modal>
      )}
      {dialog?.event_id && (
        <Details event={dialog} close={close} cvOnly={m.cvOnly} />
      )}
    </div>
  );
}
