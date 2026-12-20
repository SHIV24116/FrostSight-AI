# FrostSight AI | Recording plan

**Target length: 2 minutes 40 seconds.** Record the screen first, then add narration. The timestamps below refer to the edited demo. Source timestamps refer to the uploaded footage.

## Before recording

Use footage cleared for public display. The clip IDs below identify local test recordings and do not establish publication rights. If you substitute footage, update the narration to match what appears. Use real engine mode, automatic enhancement and fixed sampling. Record each session separately so you can cut between them without waiting for processing.

## 0:00–0:15 | Open with the decision

**Show** the original and enhanced road side by side. Freeze on a faint object before revealing boxes.

**Say** “When fog hides a road user, enhancing the image can help. But what if the enhancement makes a roadside marker look like a person? FrostSight gives the operator both views and a way to check the detection.”

## 0:15–0:40 | Follow a frame

**Show** Live Monitoring, Choose video, Auto enhancement and Upload and start. Cut to the comparison slider and switch to side-by-side view. Keep the fog label and method visible.

**Say** “We start with the original frame. A Random Forest estimates fog severity. Light fog gets a local contrast adjustment. In heavier fog we use Dark Channel Prior dehazing. The original stays available, and both views share the same video timestamp.”

## 0:40–1:10 | Inspect AI evidence

**Show** clip 15352698 near 10.00 seconds. In the recorded replay, frame 300 contained two matched vehicles and one purple foreground candidate. Toggle Show review candidates. Cut to clip 14256267 around 50.10 seconds for a weak person candidate. Use a freeze frame from the recording if needed.

**Say** “Here the detector finds a car and a truck in both views. This large box at the bottom appears only after enhancement. We keep it for review and exclude it from the count. Even agreement can be misleading. In this second example, both views suggest a person, but the evidence is weak enough to flag for inspection.”

## 1:10–1:35 | Show an event

**Show** a separate recording of clip 14256267 approaching 15.00 seconds. Hold on the pending timer, then the low-visibility event. Open the event and show its paired snapshots.

**Say** “A brief change in visibility should not trigger a sustained fog alert. Watch the timer. After ten continuous seconds of dense fog, FrostSight records an event. We can reopen the original and enhanced snapshots and see precisely when the alert occurred.”

## 1:35–1:55 | Show uncertainty

**Show** the Analytics visibility chart and agreement metric. Cut to the underexposure message in clip 19001188 near the beginning.

**Say** “Agreement measures how often detections match across views. It cannot tell us whether both views are correct. When the image is too dark to assess, FrostSight pauses detection. An empty detection count here tells us nothing about whether the road is clear.”

## 1:55–2:25 | Show the AWS implementation

**Show** [the architecture slide](architecture.png), then the test file and real terminal output. Keep a visible caption reading **Local integration test · AWS clients mocked**.

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests/test_notification_path.py -v
```

**Say** “The full recording stays on the backend. Our optional AWS path sends two snapshots and event metadata to S3. The metadata triggers Lambda, which indexes events in DynamoDB and requests high-severity email through SNS. This local integration test runs the handler with mocked AWS clients and checks duplicate delivery and severity filtering. Live cloud delivery is still unverified.”

## 2:25–2:40 | Close

**Show** the paired vehicle example beside the project title and repository URL.

**Say** “We replayed six road clips across 2,365 sampled frames. Our goal is simple. When a camera raises a concern, the operator should be able to see the source, compare the evidence and decide what deserves a closer look.”

## Submission checklist

- Check the deadline and time zone on the event's submission form. Assign one teammate to submit.
- Check the public repository while signed out. Confirm the final commit includes the README, diagram and working code. Keep genuine commit history.
- Review the recording for private information, notifications, credentials, account IDs and footage rights. Credit any third-party assets as required.
- Keep the final cut under three minutes. Upload to YouTube as public or unlisted. Play the link in a signed-out browser and check audio, captions and legibility.
- Copy the [short write-up](submission.md) into the form. Match all cloud claims to evidence visible in the video.
- Submit once per team before the cutoff and save the confirmation.
