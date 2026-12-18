"""Load explicitly supported project settings without executing shell syntax."""
import os
from pathlib import Path


SETTINGS = {
    "OPENAI_API_KEY", "OPENAI_MODEL", "ALERT_WEBHOOK_URL", "HEARTBEAT_URL",
    "INPUT_USD_PER_MILLION", "OUTPUT_USD_PER_MILLION", "SEARCH_USD_PER_CALL",
    "MAX_API_CALLS", "MAX_OUTPUT_TOKENS",
    "REASONING_EFFORT", "PROJECT_BUDGET_USD", "BUDGET_RESERVE_USD",
    "REQUEST_RESERVE_USD", "MAX_SEARCH_CALLS", "HTTP_TIMEOUT_SECONDS",
    "CACHED_INPUT_USD_PER_MILLION", "CACHE_WRITE_USD_PER_MILLION",
}


def load_env(path=None, environ=None):
    path = Path(path) if path is not None else Path(__file__).resolve().parent.parent / ".env"
    environ = os.environ if environ is None else environ
    if not path.exists():
        return
    pending = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        key, separator, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if not separator or key not in SETTINGS:
            raise ValueError("Invalid or unsupported .env setting on line " + str(number))
        if value.startswith(("'", '"')):
            if len(value) < 2 or value[-1] != value[0]:
                raise ValueError("Unclosed .env quote on line " + str(number))
            value = value[1:-1]
        if value:
            pending[key] = value
    # Parse fully before modifying the environment; existing shell values win.
    for key, value in pending.items():
        environ.setdefault(key, value)