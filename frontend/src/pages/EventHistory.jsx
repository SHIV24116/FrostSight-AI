import { useState } from "react";
import { Search, Download, ChevronLeft, ChevronRight } from "lucide-react";
import { Select, Empty } from "../components/Shared";
import { HistoryRows } from "../components/Events";
import { csvDownload, types } from "../services/data";
export default function EventHistory({ m, show }) {
  const [q, setQ] = useState(""),
    [severity, setSeverity] = useState(""),
    [page, setPage] = useState(0);
  const rows = m.events.filter(
    (e) =>
      (!severity || e.severity === severity) &&
      [types[e.event_type], e.camera_id, e.location, e.event_id, e.event_type]
        .join(" ")
        .toLowerCase()
        .includes(q.toLowerCase().trim()),
  );
  const last = Math.max(0, Math.ceil(rows.length / 10) - 1),
    index = Math.min(page, last);
  return (
    <section className="card">
      <div className="filters">
        <label className="search">
          <Search size={17} />
          <input
            type="search"
            aria-label="Search events"
            placeholder="Search events or cameras"
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              setPage(0);
            }}
          />
        </label>
        <Select
          name="Severity"
          value={severity}
          onChange={(v) => {
            setSeverity(v);
            setPage(0);
          }}
        >
          <option value="">All severities</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </Select>
        <button
          className="btn"
          disabled={!rows.length}
          onClick={() => csvDownload(rows)}
        >
          <Download />
          Export CSV
        </button>
      </div>
      {m.eventError && <p role="alert">{m.eventError}</p>}
      {rows.length ? (
        <HistoryRows
          rows={rows.slice(index * 10, index * 10 + 10)}
          show={show}
        />
      ) : (
        <Empty>No matching events</Empty>
      )}
      <div className="row">
        <span>{rows.length} events</span>
        <div className="actions">
          <button
            className="icon"
            title="Previous page"
            disabled={!index}
            onClick={() => setPage(index - 1)}
          >
            <ChevronLeft />
          </button>
          {index + 1} / {last + 1}
          <button
            className="icon"
            title="Next page"
            disabled={index >= last}
            onClick={() => setPage(index + 1)}
          >
            <ChevronRight />
          </button>
        </div>
      </div>
    </section>
  );
}
