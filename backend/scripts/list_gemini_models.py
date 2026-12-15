"""List the Gemini models your key can use. Prints names only, never the key.

    cd backend && python scripts/list_gemini_models.py

Put one of the names in backend/.env as GEMINI_MODEL=<name>, then restart the backend.
"""
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

request = urllib.request.Request(
    "https://generativelanguage.googleapis.com/v1beta/models?pageSize=100",
    headers={"x-goog-api-key": os.getenv("GEMINI_API_KEY") or ""})
try:
    with urllib.request.urlopen(request, timeout=15) as response:
        models = json.load(response)["models"]
except urllib.error.HTTPError as error:
    raise SystemExit(f"Google answered with status {error.code}. Check the key.")
except Exception as error:
    raise SystemExit(f"Could not reach Google ({type(error).__name__}).")

for model in models:
    if "generateContent" in model.get("supportedGenerationMethods", []):
        print(model["name"].removeprefix("models/"))
