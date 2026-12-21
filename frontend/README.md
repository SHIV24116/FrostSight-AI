# FrostSight dashboard

[Open the S3 demo](https://frostsight-demo-01a28a71.s3.ap-south-1.amazonaws.com/index.html) · [Local setup](../README.md#run-locally) · [AWS event path](../backend/aws/README.md)

The React and Vite dashboard has two builds. The local build starts in API mode and can switch to sample data in Settings. The hosted build is locked to demo mode. Its sample cameras, event history, notifications and metrics are independent of the private AWS deployment.

## Running the dashboard

From the frontend directory, use Node 22.12+ and run the following commands.

```sh
npm ci
npm run dev
```

Open the URL Vite prints. In Overview, drag the divider or use the arrow keys. Choose Open monitor to keep the selected camera. Try CLAHE and Dark Channel Prior on CAM 01. Dense fog uses conservative processing. Event History exports all filtered rows across pages.

Demo mode uses local stills processed by the CV engine. Camera names, events, counts and trends are simulated. See [image credits](public/demo/credits.txt).

## Rebuild the public S3 demo

From `frontend/` after `npm ci`, run this in a fresh PowerShell session. The command scopes the demo flag to the build.

```powershell
$env:VITE_DEMO_MODE = "true"
try {
    npm run build
} finally {
    Remove-Item Env:VITE_DEMO_MODE -ErrorAction SilentlyContinue
}
```

[The entry point](src/main.jsx) selects hash routing for this build, so deep links work from the HTTPS `index.html` object without server-side rewrites. Upload the contents of `dist/` to the public frontend bucket, keeping `index.html` at its root. Include the `assets/` and `demo/` directories and credits. The deployed policy grants public reads for specific files. A new build can change asset names. Update the allowlist, publish the new assets before the HTML, and verify all four pages and both comparison images without signing in.

Do not grant public writes or listing. Keep source files, credentials, uploaded videos and real event images out of the demo bucket. Never put AWS keys in `VITE_*` variables.

## Connecting FastAPI

API mode is the default. Start FastAPI from the repository root using the [backend instructions](../backend/README.md). The CV + AI badge indicates paired detection and tracking. Live Monitoring fetches matched JPEGs using the session and frame IDs from WebSocket metrics. Toggle detection boxes or pause the displayed pair while processing continues. The CV only badge indicates that the AI module is disabled. Choose Demo in Settings for offline samples. In development Vite forwards /api and /ws to http://127.0.0.1:8000 by default. Set FROSTSIGHT_BACKEND_URL before starting Vite to change it. For deployment, proxy both paths on the same origin or set VITE_API_ORIGIN at build time and enable cross-origin requests on the backend. Serve index.html for client routes.

Live streams, upload, session controls and real notifications depend on the [backend contract](../contracts/README.md). Validate those flows against FastAPI before the live demo. Use matched frames for detection overlays.

Overview uses source time. It restores the last 3,600 processed samples for the current session on reload while the backend remains running. Detection consistency counts matched objects divided by all matched and unmatched rows in that window. A dash means there were no detections. The preview counts are for the displayed frame. The bell and Recent events are session-specific. Event History keeps all sessions.

Run `node --test tests/*.test.js` for data checks and `npm run build` to produce dist/.

## History and notifications

The [API client](src/services/api.js) accepts relative FastAPI snapshot paths and absolute, time-limited S3 links. Refresh history when a cloud-only link expires. Event History shows the backend notification status. `sent` records SNS acceptance. Verify inbox delivery independently by matching the event ID. The bell is independent of SNS.

[API client](src/services/README.md) · [Hooks](src/hooks/README.md) · [Pages](src/pages/README.md) · [Components](src/components/README.md) · [Tests](tests/README.md)
