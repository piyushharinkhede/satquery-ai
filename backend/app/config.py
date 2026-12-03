from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_path: str = "data/satquery.sqlite3"
    upload_dir: str = "data/uploads"
    max_upload_mb: int = 25
    detection_model_path: str = "yolov8n.pt"
    segmentation_model_id: str = "nvidia/segformer-b0-finetuned-ade-512-512"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(env_file="backend/.env", extra="ignore")

    @property
    def origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def data_root(self) -> Path:
        return Path(__file__).resolve().parents[1]

    def resolve(self, value: str) -> Path:
        path = Path(value)
        return path if path.is_absolute() else self.data_root / path


settings = Settings()
