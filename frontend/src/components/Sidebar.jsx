import { NavLink, Link } from "react-router-dom";
import {
  Snowflake,
  Scan,
  LayoutDashboard,
  Radio,
  History,
  ChartNoAxesCombined,
  Settings,
  BookOpen,
  PanelLeftClose,
  PanelLeftOpen,
  X,
} from "lucide-react";
const links = [
  ["/", "Overview", LayoutDashboard],
  ["/live", "Live Monitoring", Radio],
  ["/events", "Event History", History],
  ["/analytics", "Analytics", ChartNoAxesCombined],
];
export default function Sidebar({ open, close, show, small, toggle }) {
  return (
    <>
      {open && (
        <button aria-label="Dismiss menu" className="shade" onClick={close} />
      )}
      <aside className={open ? "opened" : ""}>
        <div className="brand">
          <Link to="/" onClick={close} aria-label="FrostSight AI home">
            <span className="logo">
              <Scan />
              <Snowflake />
            </span>
            <b>
              FrostSight <em>AI</em>
            </b>
          </Link>
          <button
            className="icon mobile"
            onClick={close}
            aria-label="Close menu"
          >
            <X />
          </button>
        </div>
        <nav aria-label="Main">
          <small>Workspace</small>
          {links.map(([path, name, Icon]) => (
            <NavLink end to={path} title={name} key={path} onClick={close}>
              <Icon />
              <span>{name}</span>
            </NavLink>
          ))}
        </nav>
        <nav className="bottom" aria-label="Tools">
          <button
            title="Settings"
            onClick={() => {
              close();
              show("settings");
            }}
          >
            <Settings />
            <span>Settings</span>
          </button>
          <button
            title="Quick guide"
            onClick={() => {
              close();
              show("guide");
            }}
          >
            <BookOpen />
            <span>Quick guide</span>
          </button>
          <button
            className="rail-toggle"
            title={small ? "Expand sidebar" : "Collapse sidebar"}
            onClick={toggle}
          >
            {small ? <PanelLeftOpen /> : <PanelLeftClose />}
            <span>Collapse sidebar</span>
          </button>
        </nav>
      </aside>
    </>
  );
}
