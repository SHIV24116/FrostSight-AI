import {
  CloudFog,
  TriangleAlert,
  CheckCircle2,
  UserRoundSearch,
  CameraOff,
  ArrowRight,
  ChevronRight,
} from "lucide-react";
import { Link } from "react-router-dom";
import { types, stamp, title, code } from "../services/data";
import Comparison from "./Comparison";
import { Empty, Modal } from "./Shared";
const icons = {
  LOW_VISIBILITY: CloudFog,
  DETERIORATION: TriangleAlert,
  VISIBILITY_RESTORED: CheckCircle2,
  UNCERTAIN_PERSON: UserRoundSearch,
  CAMERA_OBSTRUCTION: CameraOff,
};
export function EventIcon({ event }) {
  const Icon = icons[event.event_type] || TriangleAlert;
  return (
    <span className={"square " + event.severity}>
      <Icon />
    </span>
  );
}
export function Recent({ m, show, close }) {
  return (
    <section className="card recent">
      <div className="row">
        <h2>Recent events</h2>
        <Link className="text-link" to="/events" onClick={close}>
          View all <ArrowRight size={15} />
        </Link>
      </div>
      {m.eventError && <p role="alert">{m.eventError}</p>}
      {!m.sessionEvents.length && (
        <Empty>No recent events for this session</Empty>
      )}
      {m.sessionEvents.slice(0, 5).map((e) => {
        const minutes = Math.max(
          0,
          Math.floor((m.now - Date.parse(e.timestamp)) / 60000),
        );
        return (
          <button className="entry" key={e.event_id} onClick={() => show(e)}>
            <EventIcon event={e} />
            <span>
              <strong>{types[e.event_type] || title(e.event_type)}</strong>
              <small>{e.location || code(e.camera_id)}</small>
            </span>
            <time>
              {!m.demo
                ? (e.source_ms / 1000).toFixed(1) + " s"
                : minutes < 60
                  ? minutes + "m ago"
                  : stamp(e.timestamp)}
            </time>
          </button>
        );
      })}
    </section>
  );
}
export function Details({ event: e, close, cvOnly }) {
  return (
    <Modal name={types[e.event_type] || title(e.event_type)} close={close}>
      <p>
        {e.location} · {code(e.camera_id)} · {stamp(e.timestamp)}
      </p>
      <Comparison frame={e} controls />
      <dl>
        {Object.entries({
          "Event ID": e.event_id,
          Severity: title(e.severity),
          Notification: title(e.notification_status),
          ...(cvOnly
            ? {}
            : {
                Original: e.original_objects,
                Enhanced: e.enhanced_objects,
                Unverified: e.unverified_objects,
              }),
        }).map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value ?? "—"}</dd>
          </div>
        ))}
      </dl>
      {e.n && (
        <p>
          Demo record with illustrative detection counts. The images show a
          sample from this camera.
        </p>
      )}
    </Modal>
  );
}
export function HistoryRows({ rows, show }) {
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            {["Event", "Camera", "Severity", "Time", "Notification", ""].map(
              (s) => (
                <th key={s}>{s}</th>
              ),
            )}
          </tr>
        </thead>
        <tbody>
          {rows.map((e) => (
            <tr key={e.event_id} onClick={() => show(e)}>
              <td>
                <button className="event-name">
                  <EventIcon event={e} />
                  {types[e.event_type] || title(e.event_type)}
                </button>
              </td>
              <td>{e.location || code(e.camera_id)}</td>
              <td>
                <span className={"pill " + e.severity}>
                  {title(e.severity)}
                </span>
              </td>
              <td>{stamp(e.timestamp)}</td>
              <td>{title(e.notification_status)}</td>
              <td>
                <ChevronRight size={16} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
