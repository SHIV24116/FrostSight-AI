import { useRef, useEffect } from "react";
import { ChevronDown, X, Camera } from "lucide-react";
import { code, colors, levels, title } from "../services/data";

export function Modal({ name, close, children }) {
  const ref = useRef(null);
  useEffect(() => {
    const d = ref.current;
    d.showModal();
    return () => d.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={name}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <article>
        <div className="row">
          <h2>{name}</h2>
          <button className="icon" aria-label="Close" onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </article>
    </dialog>
  );
}
export function Select({ name, value, onChange, children, icon: Icon }) {
  return (
    <label className="select">
      {Icon && <Icon size={16} />}
      <select
        aria-label={name}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        {children}
      </select>
      <ChevronDown size={15} />
    </label>
  );
}
export function CameraSelect({ m }) {
  return m.demo ? (
    <Select name="Camera" icon={Camera} value={m.camera} onChange={m.setCamera}>
      {m.cameras.map((c) => (
        <option key={c.camera_id} value={c.camera_id}>
          {code(c.camera_id)} · {c.location}
        </option>
      ))}
    </Select>
  ) : (
    <span>{m.active?.camera_id}</span>
  );
}
export function Fog({ level }) {
  return (
    <span className="pill" style={{ color: colors[levels.indexOf(level)] }}>
      <i />
      {title(level)}
      {level !== "clear" && level !== "unknown" ? " fog" : ""}
    </span>
  );
}
export function Empty({ children }) {
  return <div className="empty">{children}</div>;
}
