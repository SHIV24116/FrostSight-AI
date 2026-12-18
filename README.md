# FrostSight AI | Amazon Winter Hack

**Planning only.** The first demo follows one campus gate camera or road recording from fog assessment to an operator reviewing a stored alert. Always preserve the original view and flag uncertain evidence.

## Choose your folder

| Member | Workspace | First handoff |
|---|---|---|
| 1 | [Computer Vision](cv_engine/README.md) | A timestamped original and enhanced frame pair with fog level |
| 2 | [AI Engine](ai_engine/README.md) | Matched and unmatched objects with evidence status |
| 3 | [Backend and AWS](backend/README.md) | A working API using sample results and a timed event replay |
| 4 | [Frontend](frontend/README.md) | Overview, Live and History using sample data |

## How the pieces fit

1. React asks FastAPI to open a webcam or uploaded clip.
2. FastAPI calls the CV engine for a frame pair, then passes that same pair to the AI engine. Both engines are local Python libraries. Neither imports the other.
3. FastAPI sends video and metrics to React. Only qualifying events go to S3. Lambda records them in DynamoDB and requests SNS email for high severity.
4. React retrieves history through FastAPI. The operator can inspect both snapshots.

Read [the shared interfaces](contracts/README.md) together. Use [one example frame](contracts/frame.json) and [its event](contracts/event.json) as common test inputs. All sample values are fictional. The examples contain metadata only.

## Working together

- Use one repository and short branches such as cv/capture, ai/matching, backend/events and frontend/live. Each person edits their own folder. Keep clips, datasets, model weights, credentials and generated files out of commits.
- For changes to a shared field, unit, route or threshold, propose the change in contracts first. Include updated examples and get review from affected producers and consumers. Keep the old form working until both ends switch. Member 3 coordinates merges of shared files.
- At each check-in share one output, one failing case and any interface changes. Integrate small changes daily. Review another member's result against the same example.

## Suggested two-week checkpoints

| Days | Joint acceptance check |
|---|---|
| 1–3 | All four can explain the sample. CV shows a paired clip, AI matches synthetic boxes, backend serves sample data and React renders it independently. |
| 4–6 | Connect CV to FastAPI and React. Compare clear bypass, CLAHE and DCP. AI runs on the same clip separately. Test cloud ingestion with a synthetic event. |
| 7–9 | Replace fake detections with real results. Check frame IDs, box alignment, persistence and FPS together. |
| 10–12 | Replay dense fog for 10 seconds, continue through cooldown, then show 30 clear seconds. Verify one low-visibility event, one recovery, paired images, history and a high-severity email in the test setup. |
| 13–14 | Test blocked footage, cloud failure and restart. Record measured results including regressions. Rehearse local React and FastAPI with real AWS events. |

Prioritize one working camera and three pages. Public Amplify deployment needs a reachable HTTPS backend and secure WebSocket or a clearly labelled recorded demo. Add API Gateway, detailed analytics, RTSP and Bedrock summaries after the core demo.
