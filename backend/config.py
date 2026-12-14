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
