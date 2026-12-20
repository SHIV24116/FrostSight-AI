import { useEffect, useState } from "react";
import { Bell, Menu, ChevronDown, Clock3 } from "lucide-react";
import { useLocation } from "react-router-dom";
export default function Navbar({ m, show, open }) {
  const [seen, setSeen] = useState(null);
  const latest = m.sessionEvents[0]?.event_id;
  const [date, setDate] = useState(() => new Date());
  useEffect(() => {
    const id = setInterval(() => setDate(new Date()), 1000);
    return () => clearInterval(id);
  }, []);
  const name =
    {
      "/": "Overview",
      "/live": "Live Monitoring",
      "/events": "Event History",
      "/analytics": "Analytics",
    }[useLocation().pathname] || "Page not found";
  return (
    <header>
      <button
        className="icon mobile"
        onClick={open}
        aria-label="Open navigation"
      >
        <Menu />
      </button>
      <h1>{name}</h1>
      <div className="tools">
        <span className="clock">
          <Clock3 size={16} />
          {date.toLocaleTimeString("en-GB")}
        </span>
        <button className="mode" onClick={() => show("settings")}>
          <i />
          {m.demo
            ? "Demo mode"
            : m.problem || m.active?.state === "offline"
              ? "Offline"
              : m.synthetic
                ? "Test data"
                : m.cvOnly
                  ? "CV only"
                  : m.aiEnabled
                    ? "CV + AI"
                    : "API mode"}
          <ChevronDown size={14} />
        </button>
        <button
          className="icon bell"
          aria-label="Recent notifications"
          onClick={() => {
            setSeen(latest);
            show("alerts");
          }}
        >
          <Bell />
          {latest && latest !== seen && <i />}
        </button>
      </div>
    </header>
  );
}
