import {
  Camera,
  CloudFog,
  TriangleAlert,
  ScanLine,
  ArrowUpRight,
} from "lucide-react";
import { Link } from "react-router-dom";
import { summarize } from "../services/data";
import { CameraSelect } from "../components/Shared";
import Comparison from "../components/Comparison";
import { Recent } from "../components/Events";
import { Trends, Distribution } from "./Analytics";

function Spark({ index }) {
  const paths = [
    "0,27 12,22 24,24 36,12 48,16 60,9 72,12 84,5 96,6",
    "0,27 12,24 24,13 36,18 48,17 60,7 72,11 84,4 96,6",
    "0,28 12,25 24,25 36,9 48,21 60,18 72,23 84,11 96,9",
    "0,25 12,15 24,18 36,12 48,19 60,13 72,16 84,6 96,4",
  ];
  return (
    <svg className="spark" viewBox="0 0 96 36" aria-hidden="true">
      <defs>
        <linearGradient id={"s" + index} x1="0" y1="0" x2="0" y2="1">
          <stop stopColor="currentColor" stopOpacity=".32" />
          <stop offset="1" stopColor="currentColor" stopOpacity="0" />
        </linearGradient>
      </defs>
      <polygon
        points={paths[index] + " 96,36 0,36"}
        fill={"url(#s" + index + ")"}
      />
      <polyline
        points={paths[index]}
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinejoin="round"
      />
    </svg>
  );
}
export default function Overview({ m, show }) {
  const s = summarize(m.cameras);
  const stats = [
    [Camera, "Active cameras", m.cameras.length, "cyan"],
    [CloudFog, "Dense fog", s.dense, "amber"],
    [TriangleAlert, "Active alerts", s.alerts, "high"],
    m.cvOnly ? [ScanLine, "Processing FPS", m.cameras[0]?.fps ?? "—", "low"] : [ScanLine, "Detection consistency", s.consistency, "low"],
  ];
  return (
    <>
      <div className="stats">
        {stats.map(([Icon, name, value, color], i) => (
          <div className={"card stat " + color} key={name}>
            <div>
              <span className="square">
                <Icon />
              </span>
              {name}
            </div>
            <div>
              <b>{value}</b>
              {m.demo && <Spark index={i} />}
            </div>
          </div>
        ))}
      </div>
      <div className="columns">
        <section className="card preview">
          <div className="row">
            <h2>Camera preview</h2>
            <CameraSelect m={m} />
          </div>
          <Comparison frame={m.active} stream={!m.demo} compact />
          <Link to="/live" className="text-link preview-link">
            Open monitor <ArrowUpRight size={16} />
          </Link>
        </section>
        <Recent m={m} show={show} />
      </div>
      <div className="columns">
        <Trends m={m} />
        <Distribution m={m} />
      </div>
    </>
  );
}
