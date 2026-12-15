"""Central configuration. Values can be overridden with environment variables (see .env.example)."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _optional_float(name):
    value = os.getenv(name)
    return float(value) if value else None


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me")
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", f"sqlite:///{BASE_DIR / 'instance' / 'sentinel.db'}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Browser origins allowed to call the API (the Vite dev server by default).
    CORS_ORIGINS = os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")

    # Request limits per client address (see app/security.py). A wrong phone ending is counted
    # per client and recipient account; too many locks that account for a while.
    RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "300"))
    RATE_LIMIT_WRITES_PER_MINUTE = int(os.getenv("RATE_LIMIT_WRITES_PER_MINUTE", "60"))
    MAX_WRONG_PHONE_ENDINGS = int(os.getenv("MAX_WRONG_PHONE_ENDINGS", "5"))
    PHONE_LOCKOUT_SECONDS = int(os.getenv("PHONE_LOCKOUT_SECONDS", "600"))

    # Optional AI assistant for analysts (see app/services/assistant.py), using Google Gemini.
    # Without a key the assistant answers from templates. The key belongs in .env, never in code.
    AI_API_KEY = os.getenv("GEMINI_API_KEY") or None
    AI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    AI_TIMEOUT_SECONDS = int(os.getenv("AI_TIMEOUT_SECONDS", "25"))
    MAX_AI_ANSWERS_PER_CASE = int(os.getenv("MAX_AI_ANSWERS_PER_CASE", "5"))

    # Uploads: QR images only, small, never executed.
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_UPLOAD_MB", "5")) * 1024 * 1024
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "bmp"}

    # Optional overrides for the model-score thresholds. When unset, the values chosen on
    # the validation period (saved with the trained model) are used.
    THRESHOLD_REVIEW = _optional_float("THRESHOLD_REVIEW")
    THRESHOLD_BLOCK = _optional_float("THRESHOLD_BLOCK")

    # Paths
    DATASET_DIR = BASE_DIR / "dataset"
    MODEL_DIR = BASE_DIR / "trained_models"

    # Everything in this app is a simulation.
    SIMULATION_MODE = True


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    AI_API_KEY = None
