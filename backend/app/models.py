from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict

FogLevel = Literal["clear", "light", "moderate", "dense", "unknown"]
ObjectStatus = Literal["consistent", "persistent", "unstable", "insufficient_visibility"]
EventType = Literal["LOW_VISIBILITY", "DETERIORATION", "UNCERTAIN_PERSON", "CAMERA_OBSTRUCTION", "VISIBILITY_RESTORED"]
Severity = Literal["low", "medium", "high"]
NotificationStatus = Literal["pending", "sent", "failed", "skipped"]


class DetectionView(BaseModel):
    model_config = ConfigDict(frozen=True)
    box: tuple[int, int, int, int]
    confidence: float = Field(ge=0, le=1)


class FrameObject(BaseModel):
    model_config = ConfigDict(frozen=True)
    label: Literal["person", "bicycle", "motorcycle", "car", "bus", "truck"]
    track_id: int | None = None
    original: DetectionView | None = None
    enhanced: DetectionView | None = None
    status: ObjectStatus


class ReviewObject(FrameObject):
    review_reason: str


class FrameResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    camera_id: str
    session_id: str
    frame_id: int
    source_ms: int
    timestamp: datetime
    fog_level: FogLevel
    method: Literal["none", "clahe", "dcp", "dcp_conservative"]
    warning: str | None
    original_objects: int = Field(ge=0)
    enhanced_objects: int = Field(ge=0)
    consistent_objects: int = Field(ge=0)
    unverified_objects: int = Field(ge=0)
    state: Literal["running", "idle", "starting", "offline"]
    fps: float = Field(ge=0)
    source_name: str = ""
    is_upload: bool = False
    duration_ms: int | None = None
    quality: str | None = None
    confidence: float | None = None
    visibility_score: float | None = None
    timings_ms: dict[str, float] = Field(default_factory=dict)
    alert_states: dict[str, dict] = Field(default_factory=dict)
    totals: dict = Field(default_factory=dict)
    active_alerts: tuple[EventType, ...] = Field(default_factory=tuple)
    objects: tuple[FrameObject, ...] = Field(default_factory=tuple)
    review_objects: tuple[ReviewObject, ...] = Field(default_factory=tuple)


class EventItem(BaseModel):
    camera_id: str
    session_id: str
    frame_id: int
    source_ms: int
    timestamp: datetime
    original_objects: int
    enhanced_objects: int
    consistent_objects: int
    unverified_objects: int
    fog_level: FogLevel
    event_id: str
    location: str
    event_type: EventType
    severity: Severity
    notification_status: NotificationStatus = "skipped"
    original_url: str | None = None
    enhanced_url: str | None = None


class CameraStartRequest(BaseModel):
    camera_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")
    mode: Literal["auto", "none", "clahe", "dcp"] = "auto"
    video_id: str | None = None
    adaptive_sampling: bool = False


class SessionRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)


class StatusResponse(BaseModel):
    engine_mode: Literal["cv", "real", "fake"]
    state: Literal["running", "idle", "starting", "offline"]
    camera_id: str | None = None
    session_id: str | None = None
    message: str | None = None
    frame: FrameResult | None = None

