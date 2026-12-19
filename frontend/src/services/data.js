export const types = {
  LOW_VISIBILITY: "Dense fog detected",
  DETERIORATION: "Visibility dropping",
  UNCERTAIN_PERSON: "Unverified pedestrian",
  CAMERA_OBSTRUCTION: "Possible obstruction",
  VISIBILITY_RESTORED: "Visibility restored",
};
export const methods = {
  none: "Original",
  clahe: "CLAHE",
  dcp: "Dark Channel Prior",
  dcp_conservative: "Conservative DCP",
};
export const title = (s) =>
  s
    ?.replaceAll("_", " ")
    .toLowerCase()
    .replace(/^./, (c) => c.toUpperCase()) || "—";
export const stamp = (t) =>
  new Date(t).toLocaleString("en-GB", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
export const code = (id) => id.replace("_", " ");
export const levels = ["clear", "light", "moderate", "dense", "unknown"];
export const colors = ["#3ddbb0", "#50c6ff", "#fbbc61", "#fb7888", "#94a3b8"];
export const demoCameras = [
  "Central Avenue",
  "East Junction",
  "West Expressway",
  "North Access Road",
  "South Terminal",
  "Station Road",
].map((location, i) => {
  const n = i + 1;
  const fog_level = [
    "moderate",
    "dense",
    "light",
    "moderate",
    "clear",
    "dense",
  ][i];
  const method = [
    "dcp",
    "dcp_conservative",
    "clahe",
    "dcp",
    "none",
    "dcp_conservative",
  ][i];
  return {
    camera_id: "CAM_0" + n,
    location,
    fog_level,
    method,
    n,
    state: "running",
    active_alerts: [
      [],
      ["LOW_VISIBILITY"],
      [],
      ["DETERIORATION"],
      [],
      ["LOW_VISIBILITY"],
    ][i],
    consistent_objects: [12, 3, 6, 0, 8, 2][i],
    unverified_objects: [2, 1, 1, 0, 0, 1][i],
    original_objects: [12, 3, 6, 0, 8, 2][i],
    enhanced_objects: [14, 4, 7, 0, 8, 3][i],
    original_url: "/demo/" + n + "-none.jpg",
    enhanced_url: "/demo/" + n + "-" + method + ".jpg",
    warning: fog_level === "dense" ? "limited_visibility" : null,
  };
});
export function demoEvents(now) {
  return Array.from({ length: 36 }, (_, i) => {
    const slot = i % 6;
    const c = demoCameras[[1, 0, 4, 3, 5, 2][slot]];
    const minutes = [2, 8, 15, 24, 42, 55][slot] + Math.floor(i / 6) * 192;
    return {
      ...c,
      event_id: "EVT_" + (1042 - i),
      timestamp: new Date(now - minutes * 60000).toISOString(),
      event_type: [
        "LOW_VISIBILITY",
        "UNCERTAIN_PERSON",
        "VISIBILITY_RESTORED",
        "DETERIORATION",
        "LOW_VISIBILITY",
        "DETERIORATION",
      ][slot],
      severity: ["high", "medium", "low", "medium", "high", "medium"][slot],
      notification_status: c.fog_level === "dense" ? "sent" : "skipped",
    };
  });
}
export function demoSamples(now) {
  return Array.from({ length: 144 }, (_, i) =>
    demoCameras.map((c, j) => {
      const k = 143 - i,
        wave =
          Math.sin(i * 0.16 + j * 0.4) +
          Math.sin(i * 0.34 + j * 3) * 0.6 +
          Math.sin(i * 0.06);
      return {
        ...c,
        timestamp: new Date(now - k * 600000).toISOString(),
        fog_level: k
          ? levels[
              Math.min(3, Math.max(0, Math.round(1.4 + wave + (j % 2) * 0.5)))
            ]
          : c.fog_level,
      };
    }),
  ).flat();
}
export function summarize(samples) {
  const total = samples.reduce(
    (s, c) => s + c.consistent_objects + c.unverified_objects,
    0,
  );
  const matched = samples.reduce((s, c) => s + c.consistent_objects, 0);
  return {
    dense: samples.filter((c) => c.fog_level === "dense").length,
    alerts: samples.reduce((s, c) => s + c.active_alerts.length, 0),
    consistency: total ? Math.round((100 * matched) / total) + "%" : "—",
  };
}
export function eventsCsv(rows) {
  const keys = [
    "event_id",
    "timestamp",
    "camera_id",
    "location",
    "event_type",
    "severity",
    "fog_level",
    "notification_status",
    "consistent_objects",
    "unverified_objects",
  ];
  const quote = (x) =>
    '"' +
    String(x ?? "")
      .replace(/^(\s*[=+@-])/, "'$1")
      .replaceAll('"', '""') +
    '"';
  const text = [
    keys.join(","),
    ...rows.map((r) => keys.map((k) => quote(r[k])).join(",")),
  ].join("\r\n");
  return text;
}
export function csvDownload(rows) {
  const text = eventsCsv(rows);
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([text], { type: "text/csv;charset=utf-8" }),
  );
  a.download = "frostsight-events.csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
