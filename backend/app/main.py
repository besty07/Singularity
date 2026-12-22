"""GoldenRoute API (N6-N8 gateway collapsed into one FastAPI process). Serves the built UI at / and the API at /api."""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request, WebSocket
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import config, seed
from .api import cases, hospitals, prealerts, sim, track
from .errors import ApiError
from .services import sim_runner
from .ws import ws_endpoint

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ANN201
    seed.seed_if_empty()
    stop = asyncio.Event()
    tasks = [asyncio.create_task(sim_runner.run_sim(stop)), asyncio.create_task(sim_runner.run_purge(stop))]
    try:
        yield
    finally:
        stop.set()
        await asyncio.gather(*tasks, return_exceptions=True)


app = FastAPI(title="GoldenRoute", version="1.0.0", lifespan=lifespan,
              description="Decision support only. All hospital readiness, capability and traffic data is SIMULATED.")


@app.exception_handler(ApiError)
async def api_error(_: Request, exc: ApiError) -> JSONResponse:
    return JSONResponse(status_code=exc.status, content={"error": {"code": exc.code, "message": exc.message}})


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    first = exc.errors()[0] if exc.errors() else {}
    loc = ".".join(str(x) for x in first.get("loc", []) if x != "body")
    return JSONResponse(status_code=422, content={"error": {"code": "validation_error",
                                                            "message": f"{loc}: {first.get('msg', 'invalid input')}"}})


@app.exception_handler(Exception)
async def unhandled(_: Request, exc: Exception) -> JSONResponse:
    logging.getLogger("goldenroute").exception("unhandled error")   # trace stays in server log only
    return JSONResponse(status_code=500, content={"error": {"code": "internal_error", "message": "Something went wrong. Please retry."}})


for r in (cases.router, hospitals.router, prealerts.router, track.router, sim.router):
    app.include_router(r)


@app.api_route("/api/health", methods=["GET", "HEAD"], tags=["meta"])
def health() -> dict[str, Any]:
    return {"status": "ok", "data": "SIMULATED"}


@app.websocket("/ws")
async def websocket(ws: WebSocket, role: str = "", id: str = "") -> None:  # noqa: A002
    await ws_endpoint(ws, role, id)


# --- static frontend (built by run.sh) ---------------------------------------------------------------------------------
if config.FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=config.FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        if path.startswith("api/"):
            return JSONResponse(status_code=404, content={"error": {"code": "not_found", "message": "unknown endpoint"}})  # type: ignore[return-value]
        f = (config.FRONTEND_DIST / path).resolve()
        if path and f.is_file() and config.FRONTEND_DIST.resolve() in f.parents:
            return FileResponse(f)
        return FileResponse(config.FRONTEND_DIST / "index.html")
