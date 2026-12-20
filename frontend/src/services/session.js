// Retain metrics only. Session identity prevents frame zero colliding across uploads.
export function mergeSamples(previous, session, rows) {
  const byId = new Map(
    previous
      .filter((r) => r.session_id === session)
      .map((r) => [r.frame_id, r]),
  );
  for (const r of rows) {
    byId.set(r.frame_id, {
      session_id: session,
      frame_id: r.frame_id,
      source_ms: r.source_ms,
      fog_level: r.fog_level,
      fps: r.fps,
      visibility_score: r.visibility_score,
      method: r.method,
      active_alerts: r.active_alerts,
      consistent_objects: r.consistent_objects,
      unverified_objects: r.unverified_objects,
    });
  }
  return [...byId.values()]
    .sort((a, b) => a.frame_id - b.frame_id)
    .slice(-3600);
}

export function sourceTime(ms) {
  return (ms / 1000).toFixed(2) + " s";
}

export function agreement(matched, unmatched) {
  return matched + unmatched ? Math.round(100 * matched / (matched + unmatched)) + "%" : "—";
}
