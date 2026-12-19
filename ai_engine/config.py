"""Shared AI engine defaults. See contracts/README.md before changing thresholds."""

# Fog levels come from the CV engine and are already validated by the backend.
FOG_LEVELS = ("clear", "light", "moderate", "dense", "unknown")
UNKNOWN = "unknown"

# Only these COCO classes are part of the v1 contract. The order here is the
# order used when the detector is told which classes to keep.
LABELS = {
    0: "person",
    1: "bicycle",
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
}
COCO_CLASS_IDS = tuple(LABELS)

# Detection. Both views run through the same weights and settings so a
# difference between them comes from the pixels, not from the configuration.
DETECTION_CONFIDENCE = 0.35
DETECTION_NMS_IOU = 0.7
DETECTION_SIZE = 640
# Padded letterbox fill value used by YOLO training and inference.
LETTERBOX_FILL = 114

# Matching. A pair must be the same class and overlap above this IoU.
MATCH_IOU = 0.5

# Tracking. ByteTrack thresholds follow its common defaults; the persistence
# window is the shared five-frame agreement rule from the contracts.
TRACK_HIGH_THRESHOLD = 0.5
TRACK_LOW_THRESHOLD = 0.1
TRACK_NEW_THRESHOLD = 0.35
TRACK_BUFFER = 30
TRACK_MATCH_THRESHOLD = 0.8

PERSISTENCE_WINDOW = 5
PERSISTENCE_HITS = 4

# Drop tracking history for a track that has not appeared for this many
# processed frames. ByteTrack has already expired it by then.
HISTORY_TTL = 30

# Statuses from contracts/README.md.
CONSISTENT = "consistent"
PERSISTENT = "persistent"
UNSTABLE = "unstable"
INSUFFICIENT_VISIBILITY = "insufficient_visibility"
