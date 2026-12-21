from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    app_name: str = "FrostSight API"
    environment: str = "local"
    api_prefix: str = "/api"
    cors_origins: str = "http://localhost:5173,http://localhost:3000"
    upload_dir: Path = BACKEND / Path(".frostsight/uploads")
    event_dir: Path = BACKEND / Path(".frostsight/events")
    max_upload_bytes: int = 500 * 1024 * 1024
    live_queue_size: int = 3
    default_location: str = "Live camera"
    aws_region: str = "ap-south-1"
    aws_profile: str | None = None
    s3_bucket: str | None = None
    dynamodb_table: str | None = None
    sns_topic_arn: str | None = None
    engine_mode: str = "real"
    ai_model: Path = BACKEND.parent / "ai_engine/models/yolov8n.pt"
    model_path: Path = BACKEND.parent / "cv_engine/models/fog_v2.joblib"
    camera_stride: int = 3
    default_camera_index: int = 0
    frame_width: int = 640
    frame_height: int = 360
    event_cooldown_seconds: int = 60

    model_config = SettingsConfigDict(env_file=BACKEND / ".env", env_prefix="FROSTSIGHT_", extra="ignore")

    @property
    def allowed_origins(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    def resolve_video(self, video_id: str) -> Path | None:
        """Resolve only backend-issued IDs, never a caller supplied filesystem path."""
        if not video_id.startswith("V_") or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_" for c in video_id):
            return None
        candidates = list(self.upload_dir.glob(f"{video_id}_*"))
        return candidates[0] if len(candidates) == 1 and candidates[0].is_file() else None


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.event_dir.mkdir(parents=True, exist_ok=True)
    return settings

