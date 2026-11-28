"""Load only the local OpenAI key; production uses its process environment."""

import os
from pathlib import Path


def load_local_openai_key(path: Path) -> None:
    """Keep a manually entered local key out of Git and process arguments."""
    if "OPENAI_API_KEY" in os.environ or not path.is_file():
        return
    with path.open(encoding="utf-8") as local_file:
        for line in local_file:
            if line.startswith("OPENAI_API_KEY="):
                os.environ["OPENAI_API_KEY"] = line.partition("=")[2].strip()
                return
