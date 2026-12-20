import test from "node:test";
import assert from "node:assert/strict";
import { mergeSamples, sourceTime } from "../src/services/session.js";
import { summarize } from "../src/services/data.js";

const row = frame_id => ({
  frame_id, source_ms: frame_id * 50, fog_level: "dense", active_alerts: [],
  consistent_objects: 1, unverified_objects: 1,
});

test("backfill deduplicates WebSocket frames and sorts by video order", () => {
  const ws = mergeSamples([], "A", [row(6)]);
  const merged = mergeSamples(ws, "A", [row(0), row(3), row(6)]);
  assert.deepEqual(merged.map(s => s.frame_id), [0, 3, 6]);
  assert.equal(sourceTime(merged[2].source_ms), "0.30 s");
  assert.equal(summarize(merged).consistency, "50%");
});

test("a restarted camera has an independent timeline", () => {
  const old = mergeSamples([], "A", [row(0), row(7)]);
  const next = mergeSamples(old, "B", [{...row(0), consistent_objects: 0, unverified_objects: 0}]);
  assert.equal(next.length, 1);
  assert.equal(summarize(next).consistency, "—");
});


test("batched history preserves timing, method and visibility measurements", () => {
  const current = {...row(6), fps: 9, method: "dcp", visibility_score: 42};
  const rows = mergeSamples([], "A", [row(0), row(3), current, current]);
  assert.equal(rows.length, 3);
  assert.equal(rows[2].visibility_score, 42);
  assert.equal(rows[2].method, "dcp");
  assert.equal(rows[2].fps, 9);
});
