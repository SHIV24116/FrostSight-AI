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
import { colors, levels, title, summarize } from "../services/data";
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
  for (const s of m.samples) {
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
  return (
    <section className="card trends">
      <div className="row">
        <h2>Visibility trend</h2>
        <Select name="Trend range" value={hours} onChange={(n) => setHours(+n)}>
          {[1, 6, 12, 24].map((h) => (
            <option key={h} value={h}>
              Last {h} hour{h === 1 ? "" : "s"}
            </option>
          ))}
        </Select>
      </div>
      {bins.some((b) => b.points) ? (
        <div className="chart">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart
              data={bins}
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
              <XAxis {...axis} dataKey="time" minTickGap={24} tickMargin={12} />
              <YAxis
                {...axis}
                width={73}
                ticks={[0, 1, 2, 3]}
                tickFormatter={(v) => title(levels[v])}
                domain={[0, 3]}
                tickMargin={10}
              />
              <Tooltip
                contentStyle={tip}
                formatter={(v) => [v + " / 3", "Mean fog severity"]}
              />
              <Area
                type="monotone"
                dataKey="severity"
                isAnimationActive={false}
                stroke="#39d8f4"
                strokeWidth={2.5}
                fill="url(#fogFill)"
                dot={!m.demo}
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
  const bins = levels.map((l, i) => ({
    name: l,
    color: colors[i],
    count: m.samples.filter((x) => x.fog_level === l).length,
  }));
  let sum = 0;
  const stops = bins
    .map((x) => {
      const start = sum;
      sum += (x.count * 100) / m.samples.length;
      return x.color + " " + start + "% " + sum + "%";
    })
    .join(",");
  return (
    <section className="card">
      <div className="row">
        <h2>Fog distribution</h2>
      </div>
      {!m.samples.length ? (
        <Empty>No measurements yet</Empty>
      ) : (
        <div className="distribution">
          <div
            className="ring"
            style={{ background: "conic-gradient(" + stops + ")" }}
          >
            <div>
              {m.samples.length}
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
                  <b>{((100 * x.count) / m.samples.length).toFixed(1)}%</b>
                </p>
              ))}
          </div>
        </div>
      )}
    </section>
  );
}
export default function Analytics({ m }) {
  const data = [
    ...new Set([...m.cameras, ...m.events].map((c) => c.camera_id)),
  ].map((id) => ({
    id,
    events: m.events.filter((e) => e.camera_id === id).length,
  }));
  const s = summarize(m.samples);
  return (
    <>
      <p>
        {m.demo
          ? "Simulated camera samples from the last 24 hours."
          : "Up to 3,600 recent samples collected in this tab."}{" "}
        Trends show average fog severity from clear (0) to dense (3).
      </p>
      <div className="columns">
        <Trends m={m} />
        <Distribution m={m} />
      </div>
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
          {m.cvOnly ? <Empty>AI detection is unavailable in CV-only mode.</Empty> : <div className="summary">
            <b>{s.consistency}</b>
            <p>
              Share of sampled detections matched across both views. Agreement
              does not establish accuracy.
            </p>
          </div>}
        </section>
      </div>
    </>
  );
}
