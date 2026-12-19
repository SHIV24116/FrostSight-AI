import test from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import {
  demoCameras,
  demoSamples,
  demoEvents,
  methods,
  summarize,
  eventsCsv,
} from "../src/services/data.js";

test("every demo enhancement has a local image", () => {
  for (const camera of demoCameras)
    for (const method of Object.keys(methods)) {
      const file = new URL(
        "../public/demo/" + camera.n + "-" + method + ".jpg",
        import.meta.url,
      );
      assert.ok(existsSync(file), file.href);
    }
});
test("latest analytics samples match the overview", () => {
  const summary = summarize(demoCameras);
  assert.deepEqual(summary, { dense: 2, alerts: 3, consistency: "86%" });
  assert.deepEqual(
    summarize(demoSamples(Date.now()).slice(-demoCameras.length)),
    summary,
  );
  assert.equal(summarize([]).consistency, "—");
});
test("export includes only selected rows and escapes spreadsheet content", () => {
  const [event] = demoEvents(Date.now());
  const csv = eventsCsv([{ ...event, location: '=A1,"road"' }]);
  assert.equal(csv.split("\r\n").length, 2);
  assert.ok(csv.includes(event.event_id));
  assert.ok(csv.includes(`"'=A1,""road"""`));
});
