import axios from "axios";

export const origin = (import.meta.env.VITE_API_ORIGIN || "").replace(
  /\/$/,
  "",
);
const api = axios.create({ baseURL: origin, timeout: 12000 });
export const status = () => api.get("/api/status").then((r) => r.data);
export const samples = (session_id, after) =>
  api
    .get("/api/samples", { params: { session_id, after } })
    .then((r) => r.data);
export const history = (id) =>
  api.get("/api/events", { params: { camera_id: id } }).then((r) => r.data);
export const stop = (session_id) =>
  api.post("/api/camera/stop", { session_id });
export async function start(camera_id, mode, file, adaptive_sampling = false) {
  let video_id;
  if (file) {
    const body = new FormData();
    body.append("file", file);
    video_id = (await api.post("/api/upload", body, { timeout: 120000 })).data
      .video_id;
    if (!video_id) throw new Error("The upload returned no video ID.");
  }
  return (await api.post("/api/camera/start", { camera_id, mode, video_id, adaptive_sampling }))
    .data;
}
export function subscribe(receive, closed) {
  const url = new URL("/ws/metrics", origin || window.location.origin);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  const ws = new WebSocket(url);
  ws.onmessage = (e) => {
    try {
      receive(JSON.parse(e.data));
    } catch {
      ws.close();
    }
  };
  ws.onclose = closed;
  return () => {
    ws.onclose = null;
    ws.onmessage = null;
    ws.close();
  };
}
export function asset(url) {
  if (!url) return undefined;
  return url.startsWith("/") ? origin + url : url;
}
export const errorText = (e) =>
  e.response?.data?.detail?.message ||
  e.response?.data?.detail?.[0]?.msg ||
  e.response?.data?.message ||
  e.response?.data?.detail?.toString() ||
  e.message ||
  "Connection failed.";
