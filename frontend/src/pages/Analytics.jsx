import { agreement, sourceTime } from "../services/session";
import { useState } from "react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  BarChart,
  Bar,
} from "recharts";
import { Select, Empty } from "../components/Shared";
import { colors, levels, title, summarize, methods, types } from "../services/data";
const axis = {
  tick: { fill: "#92a5bc", fontSize: 11 },
  axisLine: false,
  tickLine: false,
};
const tip = {
  background: "#142338",
  border: "1px solid #334861",
  borderRadius: 8,
};
export function Trends({ m }) {
  const [hours, setHours] = useState(m.demo ? 24 : 1);
  const end = Math.max(m.now, Date.now()),
    start = end - hours * 3600000;
  const bins = Array.from({ length: 24 }, (_, i) => ({
    time: new Date(start + i * hours * 150000).toLocaleTimeString("en-GB", {
      hour: "2-digit",
      minute: "2-digit",
    }),
    total: 0,
    points: 0,
  }));
  for (const s of m.demo ? m.samples : []) {
    const b =
      bins[
        Math.min(
          23,
          Math.floor((Date.parse(s.timestamp) - start) / (hours * 150000)),
        )
      ];
    const n = levels.indexOf(s.fog_level);
    if (b && n >= 0 && n < 4) {
      b.total += n;
      b.points++;
      b.severity = +(b.total / b.points).toFixed(2);
    }
  }
  const series = m.demo
    ? bins
    : m.samples.map((s) => ({
        time: s.source_ms,
        severity: levels.indexOf(s.fog_level),
      }));
  return (
    <section className="card trends">
      <div className="row">
        <h2>Visibility trend</h2>
        {m.demo ? (
          <Select
            name="Trend range"
            value={hours}
            onChange={(n) => setHours(+n)}
          >
            {[1, 6, 12, 24].map((h) => (
              <option key={h} value={h}>
                Last {h} hour{h === 1 ? "" : "s"}
              </option>
            ))}
          </Select>
        ) : (
          <span>Video time</span>
        )}
      </div>
      {(m.demo ? bins.some((b) => b.points) : series.length > 0) ? (
        <div className="chart">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart
              data={series}
              margin={{ top: 8, right: 12, bottom: 0, left: 0 }}
            >
              <defs>
                <linearGradient id="fogFill" x1="0" y1="0" x2="0" y2="1">
                  <stop stopColor="#32cceb" stopOpacity=".32" />
                  <stop offset="1" stopColor="#32cceb" stopOpacity="0" />
                </linearGradient>
              </defs>
              <CartesianGrid
                vertical={false}
                stroke="#253448"
                strokeDasharray="4 5"
              />
              <XAxis
                {...axis}
                dataKey="time"
                minTickGap={24}
                tickMargin={12}
                {...(!m.demo && {
                  type: "number",
                  domain: [0, Math.max(1000, series.at(-1)?.time || 0)],
                  tickFormatter: sourceTime,
                })}
              />
              <YAxis
                {...axis}
                width={73}
                ticks={m.demo ? [0, 1, 2, 3] : [0, 1, 2, 3, 4]}
                tickFormatter={(v) => title(levels[v])}
                domain={m.demo ? [0, 3] : [0, 4]}
                tickMargin={10}
              />
              <Tooltip
                contentStyle={tip}
                labelFormatter={m.demo ? undefined : sourceTime}
                formatter={(v) =>
                  m.demo
                    ? [v + " / 3", "Mean fog severity"]
                    : [title(levels[v]), "Visibility"]
                }
              />
              <Area
                type={m.demo ? "monotone" : "stepAfter"}
                dataKey="severity"
                isAnimationActive={false}
                stroke="#39d8f4"
                strokeWidth={2.5}
                fill="url(#fogFill)"
                dot={series.length === 1}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <Empty>No usable measurements for this time range</Empty>
      )}
    </section>
  );
}
export function Distribution({ m }) {
  const totals = !m.demo && m.active?.totals?.count ? m.active.totals : null;
  const count = totals?.count ?? m.samples.length;
  const bins = levels.map((l, i) => ({
    name: l,
    color: colors[i],
    count: totals ? (totals.fog[l] ?? 0) : m.samples.filter((x) => x.fog_level === l).length,
  }));
  let sum = 0;
  const stops = bins
    .map((x) => {
      const start = sum;
      sum += (x.count * 100) / count;
      return x.color + " " + start + "% " + sum + "%";
    })
    .join(",");
  return (
    <section className="card">
      <div className="row">
        <h2>Fog distribution</h2>
      </div>
      {!count ? (
        <Empty>No measurements yet</Empty>
      ) : (
        <div className="distribution">
          <div
            className="ring"
            style={{ background: "conic-gradient(" + stops + ")" }}
          >
            <div>
              {count}
              <small>Samples</small>
            </div>
          </div>
          <div>
            {bins
              .filter((x) => x.count)
              .map((x) => (
                <p key={x.name}>
                  <i style={{ background: x.color }} />
                  {title(x.name)}
                  <b>{((100 * x.count) / count).toFixed(1)}%</b>
                </p>
              ))}
          </div>
        </div>
      )}
    </section>
  );
}
function SessionCharts({ m }) {
  const [metric, select] = useState("visibility_score");
  const options = { visibility_score: "Visibility index", fps: "Processing FPS",
    ...(!m.cvOnly && { agreement: "Frame agreement (%)", objects: "Object count" }) };
  const rows = m.samples.map((s) => {
    const objects = s.consistent_objects + s.unverified_objects;
    return { ...s, objects, agreement: objects ? Math.round(100 * s.consistent_objects / objects) : null };
  });
  const totals = m.active?.totals;
  return <>
    <div className="columns">
      <section className="card">
        <div className="row">
          <h2>Frame history</h2>
          <Select name="History metric" value={metric} onChange={select}>
            {Object.entries(options).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          </Select>
        </div>
        {rows.some(r => r[metric] != null) ? <div className="chart">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={rows}>
              <CartesianGrid stroke="#253448" vertical={false}/>
              <XAxis {...axis} dataKey="source_ms" type="number" domain={[0,"dataMax"]} tickFormatter={sourceTime}/>
              <YAxis {...axis} domain={[0, ["visibility_score","agreement"].includes(metric) ? 100 : "auto"]}/>
              <Tooltip contentStyle={tip} labelFormatter={sourceTime}/>
              <Area name={options[metric]} dataKey={metric} stroke="#53def5" fill="#163447" isAnimationActive={false}/>
            </AreaChart>
          </ResponsiveContainer>
        </div> : <Empty>No measurements for this metric</Empty>}
      </section>
      <section className="card sessionCharts">
        <h2>Enhancement methods</h2>
        {Object.entries(totals?.methods || {}).map(([key,n]) =>
          <div className="row" key={key}><span>{methods[key]}</span><b>{n} ({(100*n/totals.count).toFixed(1)}%)</b></div>)}
      </section>
    </div>
    <div className="columns">
      <section className="card sessionCharts">
        <h2>Session comparison</h2>
        <p>Up to ten completed sessions seen in this tab</p>
        {!m.history.length && <Empty>No completed sessions yet</Empty>}
        {m.history.map(f => <div className="row sessionRow" key={f.session_id}>
          <span>{f.source_name} · {new Date(f.timestamp).toLocaleTimeString()}</span>
          <span>{f.totals.count} frames · {f.fps} FPS · {agreement(f.totals.matched,f.totals.unverified)} agreement</span>
        </div>)}
      </section>
      <section className="card sessionCharts">
        <h2>Alert timeline</h2>
        {!m.sessionEvents.length && <Empty>No events for this session</Empty>}
        {[...m.sessionEvents].reverse().map(e => <div className="row" key={e.event_id}>
          <time>{sourceTime(e.source_ms)}</time><span>{types[e.event_type]}</span>
        </div>)}
      </section>
    </div>
  </>;
}

export default function Analytics({ m }) {
  const data = [
    ...new Set([...m.cameras, ...m.sessionEvents].map((c) => c.camera_id)),
  ].map((id) => ({
    id,
    events: m.sessionEvents.filter((e) => e.camera_id === id).length,
  }));
  const s = summarize(m.samples);
  return (
    <>
      <p>
        {m.demo
          ? "Simulated camera samples from the last 24 hours."
          : "Latest 3,600 processed frames from this session."}{" "}
        {m.demo
          ? "Trends show mean severity."
          : "Unknown means visibility could not be assessed."}
      </p>
      <div className="columns">
        <Trends m={m} />
        <Distribution m={m} />
      </div>
      {!m.demo && m.active?.totals?.count > 0 && <SessionCharts m={m} />}
      <div className="columns">
        <section className="card">
          <div className="row">
            <h2>Recorded events by camera</h2>
          </div>
          {data.length ? (
            <div className="chart">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data}>
                  <XAxis dataKey="id" {...axis} />
                  <YAxis width={24} allowDecimals={false} {...axis} />
                  <Tooltip contentStyle={tip} cursor={{ fill: "#1a2a42" }} />
                  <Bar
                    dataKey="events"
                    fill="#768eff"
                    maxBarSize={48}
                    radius={[6, 6, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <Empty>No event records</Empty>
          )}
        </section>
        <section className="card">
          <div className="row">
            <h2>Detection consistency</h2>
          </div>
          {m.cvOnly ? (
            <Empty>AI detection is unavailable in CV-only mode.</Empty>
          ) : (
            <div className="summary">
              <b>{m.active?.totals?.count ? agreement(m.active.totals.matched,m.active.totals.unverified) : s.consistency}</b>
              <p>
                Share of sampled detections matched across both views. Agreement
                does not establish accuracy.
              </p>
            </div>
          )}
        </section>
      </div>
    </>
  );
}
