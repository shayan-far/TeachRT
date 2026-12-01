"""Runtime configuration loaded from environment variables and an optional root .env file."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


_load_dotenv(ROOT / ".env")

SOURCE = os.getenv("EEG_SOURCE", "sim")  # "sim" or "brainflow"

WINDOW_S = 2.0
TICK_S = 0.5
CALIB_SECONDS = float(os.getenv("CALIB_SECONDS", "10"))

DATA_DIR = Path(os.getenv("DATA_DIR", ROOT / "data"))
LOG_DIR = DATA_DIR / "logs"          # RTTraceLog JSONL files
PROFILE_DIR = DATA_DIR / "profiles"  # Concept Delta Memory profiles

# Per-session byte cap for RTTraceLog; keyframes widen tolerance as usage approaches this limit.
LOG_BUDGET_BYTES = int(os.getenv("LOG_BUDGET_BYTES", str(2_000_000)))

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini")  # "gemini" or "none"
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
LLM_TIMEOUT_S = float(os.getenv("LLM_TIMEOUT_S", "12"))

# BrainFlow settings (used when EEG_SOURCE=brainflow; -1 selects BrainFlow's synthetic board).
BRAINFLOW_BOARD_ID = int(os.getenv("BRAINFLOW_BOARD_ID", "-1"))
SERIAL_PORT = os.getenv("SERIAL_PORT", "")
