"""Prepare the Flask deployment from the repository root, without local secrets."""
from pathlib import Path
import shutil

stage = Path(".netlify/api-stage")
stage.mkdir(parents=True, exist_ok=True)
patterns = ["api/index.py", "backend/**/*.py", "templates/**/*.tex", "data/products.csv", "vercel.json"]
files = {
    source for pattern in patterns for source in Path(".").glob(pattern)
    if not set(source.parts) & {"tests", "venv", ".venv"} and not source.is_symlink()
}
# Remove obsolete staged sources without touching the Vercel project link.
for pattern in patterns:
    for previous in stage.glob(pattern):
        if previous.relative_to(stage) not in files:
            previous.unlink()
for source in files:
    target = stage / source
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)

# The HTTP API doesn't launch the standalone MCP server, migrations or tests.
requirements = Path("requirements.txt").read_text().splitlines(keepends=True)
(stage / "requirements.txt").write_text("".join(
    line for line in requirements if not line.startswith(("pytest", "mcp>=", "alembic"))
))
(stage / ".python-version").write_text("3.12\n")
