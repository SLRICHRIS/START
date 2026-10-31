import json
from pathlib import Path

from start_api.app import create_app
from start_api.config import Settings

root = Path(__file__).resolve().parents[1]
config = Settings(
    _env_file=None,
    env="testing",
    database_url="sqlite://",
    key_pepper="schema-only-placeholder-not-a-credential",
    enable_docs=True,
)
path = root / "docs/api/openapi.json"
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(create_app(config).openapi(), indent=2) + "\n")
print("Exported API contract")
