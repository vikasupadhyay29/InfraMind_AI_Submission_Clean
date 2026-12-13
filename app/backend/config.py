"""Application configuration and versioned Gemini model registry loader."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List
import yaml
from dotenv import load_dotenv

APP_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(APP_ROOT / ".env")


@dataclass(frozen=True)
class WorkloadModelConfig:
    """Model routing profile for a specific engineering workload."""

    primary: str
    fallback: str = "gemini-3.8-flash"
    temperature: float = 0.2
    max_output_tokens: int = 1536
    timeout_seconds: float = 15.0
    dimensions: int = 768


@dataclass
class Settings:
    """Runtime configuration parsed strictly from environment and registry YAML."""

    app_env: str = os.getenv("APP_ENV", "development")
    port: int = int(os.getenv("PORT", "3980"))
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip() or os.getenv("GOOGLE_API_KEY", "").strip()
    use_vertex_ai: bool = os.getenv("USE_VERTEX_AI", "false").lower() == "true"
    gcp_project: str = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip()
    gcp_location: str = os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1").strip()
    demo_mfa_code: str = os.getenv("DEMO_MFA_CODE", "482917").strip()
    sqlite_db_path: Path = Path(os.getenv("SQLITE_DB_PATH", str(APP_ROOT / "data" / "inframind.db")))
    registry_path: Path = Path(os.getenv("MODEL_REGISTRY_PATH", str(APP_ROOT / "models_registry.yaml")))
    allowed_origins: List[str] = field(default_factory=lambda: [
        o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3980,http://127.0.0.1:3980").split(",") if o.strip()
    ])
    registry_version: str = "2026.11.28"
    workloads: Dict[str, WorkloadModelConfig] = field(default_factory=dict)

    def load_registry(self) -> None:
        """Load versioned model routing profiles from YAML."""
        if not self.registry_path.exists():
            return
        with open(self.registry_path, "r", encoding="utf-8") as fh:
            data: Dict[str, Any] = yaml.safe_load(fh) or {}
        self.registry_version = str(data.get("version", self.registry_version))
        raw_workloads = data.get("workloads", {})
        self.workloads = {
            name: WorkloadModelConfig(**cfg) for name, cfg in raw_workloads.items()
        }

    def get_workload(self, name: str) -> WorkloadModelConfig:
        """Return model config for requested workload or safe general default."""
        return self.workloads.get(name) or WorkloadModelConfig(primary="gemini-3.8-flash", fallback="gemini-4-hydrogen")

    @property
    def is_live_gemini_configured(self) -> bool:
        """True when a Gemini API key or Vertex AI project is configured."""
        return bool(self.gemini_api_key or (self.use_vertex_ai and self.gcp_project))


settings = Settings()
settings.load_registry()
