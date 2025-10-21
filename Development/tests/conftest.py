from __future__ import annotations

import sys
from pathlib import Path


def pytest_sessionstart(session):  # type: ignore[no-redef]
    # Ensure src/ is importable
    repo_root = Path(__file__).resolve().parents[1]
    src = repo_root / "src"
    sys.path.insert(0, str(src))

