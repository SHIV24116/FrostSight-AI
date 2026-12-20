from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import FileResponse

from .main import app

FRONTEND_DIST = Path(__file__).resolve().parents[2].joinpath("frontend", "dist").resolve()


@app.get("/{path:path}", include_in_schema=False)
async def frontend(path: str):
    if path in {"api", "ws"} or path.startswith(("api/", "ws/")):
        raise HTTPException(status_code=404)

    candidate = (FRONTEND_DIST / path).resolve()
    if candidate.is_relative_to(FRONTEND_DIST) and candidate.is_file():
        return FileResponse(candidate)
    return FileResponse(FRONTEND_DIST / "index.html")
