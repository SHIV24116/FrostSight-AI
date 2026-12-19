import { useState, useEffect, useMemo, useCallback } from "react";
import * as api from "../services/api";
import { demoCameras, demoEvents, demoSamples } from "../services/data";

export default function useMonitor() {
  const [demo, setDemo] = useState(true);
  const [camera, setCamera] = useState("CAM_01");
  const [now, setNow] = useState(Date.now);
  const [frame, setFrame] = useState(null);
  const [events, setEvents] = useState([]);
  const [samples, setSamples] = useState([]);
  const [problem, setProblem] = useState("");
  const [eventError, setEventError] = useState("");
  const [reload, setReload] = useState(0);
  const refresh = useCallback(() => setReload((n) => n + 1), []);
  const demoData = useMemo(
    () => ({ events: demoEvents(now), samples: demoSamples(now) }),
    [now],
  );
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 60000);
    return () => clearInterval(id);
  }, []);
  useEffect(() => {
    if (demo) return;
    let gone = false,
      busy = false,
      disconnect,
      retry,
      last,
      stamp = 0;
    function update(f, authoritative = false) {
      if (gone || !f?.state) return;
      if (f.state === "running") {
        if (!f.session_id || !Array.isArray(f.active_alerts) || !f.timestamp)
          return;
        if (!authoritative && f.session_id !== last?.session_id) {
          poll();
          return;
        }
        if (last?.session_id === f.session_id && f.frame_id <= last.frame_id)
          return;
        if (Date.now() - stamp > 950) {
          stamp = Date.now();
          setSamples((old) =>
            [
              ...old.filter((x) => Date.parse(x.timestamp) > stamp - 86400000),
              f,
            ].slice(-3600),
          );
        }
      }
      last = f;
      setFrame(f);
      setProblem("");
    }
    async function poll() {
      if (gone || busy) return;
      busy = true;
      const before = last;
      try {
        const f = await api.status();
        if (gone) return;
        if (last === before) update(f, true);
        if (!disconnect && !retry)
          disconnect = api.subscribe(update, () => {
            disconnect = null;
            retry = setTimeout(() => {
              retry = null;
              poll();
            }, 5000);
          });
      } catch {
        if (!gone) {
          setFrame(null);
          last = null;
          setProblem(
            "Backend unavailable. Check FastAPI or switch to demo mode.",
          );
        }
      } finally {
        busy = false;
      }
    }
    poll();
    const timer = setInterval(poll, 4000);
    return () => {
      gone = true;
      clearInterval(timer);
      clearTimeout(retry);
      disconnect?.();
    };
  }, [demo, reload]);
  const id = frame?.camera_id || camera;
  useEffect(() => {
    if (demo) return;
    let gone = false;
    setEvents([]);
    async function read() {
      try {
        const rows = await api.history(id);
        if (!Array.isArray(rows)) throw Error();
        if (!gone) {
          setEvents(rows);
          setEventError("");
        }
      } catch {
        if (!gone) setEventError("Could not refresh event history.");
      }
    }
    read();
    const timer = setInterval(read, 30000);
    return () => {
      gone = true;
      clearInterval(timer);
    };
  }, [demo, id, reload]);
  const active = demo ? demoCameras.find((c) => c.camera_id === camera) : frame;
  function switchMode() {
    setFrame(null);
    setProblem("");
    setEvents([]);
    setSamples([]);
    setEventError("");
    setCamera("CAM_01");
    setDemo(!demo);
  }
  return {
    demo,
    switchMode,
    camera,
    setCamera,
    active,
    now,
    refresh,
    problem,
    eventError,
    cameras: demo ? demoCameras : frame?.state === "running" ? [frame] : [],
    samples: demo ? demoData.samples : samples,
    events: demo ? demoData.events : events,
  };
}
