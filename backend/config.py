from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal, Optional
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("VERIFLOW_DATA_DIR", str(BACKEND_DIR / "data"))).expanduser()
SAMPLE_INVOICES_DIR = BACKEND_DIR / "sample_invoices"
UPLOAD_DIR = DATA_DIR / "uploads"
RENDER_DIR = DATA_DIR / "renders"
DB_PATH = DATA_DIR / "ap_ledger.db"
POLICY_FILE = DATA_DIR / "policy_config.json"

for d in (DATA_DIR, SAMPLE_INVOICES_DIR, UPLOAD_DIR, RENDER_DIR):
    d.mkdir(parents=True, exist_ok=True)


class PolicyConfig(BaseModel):
    """Runtime-configurable AP policy thresholds and AI extraction engine settings."""

    tolerance_percent: float = Field(default=2.0, ge=0.0, le=25.0)
    tolerance_max_abs: float = Field(default=150.0, ge=0.0, le=10000.0)
    duplicate_window_days: int = Field(default=30, ge=1, le=365)
    duplicate_similarity_threshold: float = Field(default=0.72, ge=0.3, le=0.99)
    fuzzy_po_threshold: float = Field(default=0.50, ge=0.2, le=0.95)
    min_extraction_confidence: float = Field(default=0.70, ge=0.3, le=0.99)
    ai_provider: Literal["auto", "gemini", "openai", "local_ocr"] = "auto"
    gemini_model: str = "gemini-2.5-flash"
    openai_model: str = "gpt-4o"
    gemini_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None


def load_policy() -> PolicyConfig:
    env_gemini = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    env_openai = os.getenv("OPENAI_API_KEY")
    if POLICY_FILE.exists():
        try:
            raw = json.loads(POLICY_FILE.read_text(encoding="utf-8"))
            cfg = PolicyConfig(**raw)
            if not cfg.gemini_api_key and env_gemini:
                cfg.gemini_api_key = env_gemini
            if not cfg.openai_api_key and env_openai:
                cfg.openai_api_key = env_openai
            return cfg
        except Exception:
            pass
    return PolicyConfig(gemini_api_key=env_gemini, openai_api_key=env_openai)


def save_policy(cfg: PolicyConfig) -> PolicyConfig:
    POLICY_FILE.write_text(cfg.model_dump_json(indent=2), encoding="utf-8")
    return cfg
