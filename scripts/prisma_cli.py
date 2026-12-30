"""Run the Prisma CLI with local engine paths and venv PATH configured.

Usage:
    .venv\\Scripts\\python.exe scripts/prisma_cli.py db push
    .venv\\Scripts\\python.exe scripts/prisma_cli.py generate
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.db import configure_prisma_env, load_root_env  # noqa: E402


def main() -> int:
    load_root_env()
    configure_prisma_env()
    venv_scripts = PROJECT_ROOT / ".venv" / "Scripts"
    if venv_scripts.exists():
        os.environ["PATH"] = str(venv_scripts) + os.pathsep + os.environ.get("PATH", "")
    os.chdir(PROJECT_ROOT)
    proc = subprocess.run(
        [sys.executable, "-m", "prisma", *sys.argv[1:]],
        env=os.environ.copy(),
    )
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
