# Member 4 · Frontend

Build the operator dashboard with React and Tailwind. Start with the shared JSON and labelled placeholders for video. Switch data sources through one service.

Read the [team plan](../README.md) and [v1 interfaces](../contracts/README.md) first. Work through these folders in order and add tests as you go.

- [src/services](src/services/README.md) — Plan mock and FastAPI clients with identical methods.
- [src/hooks](src/hooks/README.md) — Plan useMetrics and useSession.
- [src/components](src/components/README.md) — Plan feed panels, comparison slider, status badges, metric tiles and event rows.
- [src/pages](src/pages/README.md) — Plan Overview for camera counts, trends and recent alerts.
- [tests](tests/README.md) — Check empty history, loading, failed upload, offline camera, reconnect, expired image links and unknown visibility.

Before integration, document your setup, dependency versions, test command and a sample result here. Keep module-specific dependencies in this folder.

## Running the dashboard

From the frontend directory, use Node 22.12+ and run the following commands.

```sh
npm ci
npm run dev
```

Open the URL Vite prints. In Overview, drag the divider or use the arrow keys. Choose Open monitor to keep the selected camera. Try CLAHE and Dark Channel Prior on CAM 01. Dense fog uses conservative processing. Event History exports all filtered rows across pages.

Demo mode uses local stills processed by the CV engine. Camera names, events, counts and trends are simulated. See [image credits](public/demo/credits.txt).

## Connecting FastAPI

API mode is the default. Start FastAPI from the repository root using the [backend instructions](../backend/README.md). The CV + AI badge indicates paired detection and tracking. Live Monitoring fetches matched JPEGs using the session and frame IDs from WebSocket metrics. Toggle detection boxes or pause the displayed pair while processing continues. The CV only badge indicates that the AI module is disabled. Choose Demo in Settings for offline samples. In development Vite forwards /api and /ws to http://127.0.0.1:8000 by default. Set FROSTSIGHT_BACKEND_URL before starting Vite to change it. For deployment, proxy both paths on the same origin or set VITE_API_ORIGIN at build time and enable cross-origin requests on the backend. Serve index.html for client routes.

Live streams, upload, session controls and real notifications depend on the [backend contract](../contracts/README.md). Validate those flows against FastAPI before the live demo. Use matched frames for detection overlays.

Overview uses source time. It restores the last 3,600 processed samples for the current session on reload while the backend remains running. Detection consistency counts matched objects divided by all matched and unmatched rows in that window. A dash means there were no detections. The preview counts are for the displayed frame. The bell and Recent events are session-specific. Event History keeps all sessions. The bell indicates new records, independent of AWS delivery.

Run `node --test tests/*.test.js` for data checks and `npm run build` to produce dist/.
