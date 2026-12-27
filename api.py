"""Local-first HTTP API. Do not expose directly to the public internet."""
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
import json

from . import __version__
from .engine import analyze
from .io import read_csv_bytes, MAX_BYTES
from .sample import make_sample, RULES

app = FastAPI(title="DataGuard AI", version=__version__, description="Local tabular data quality monitoring.")
web = Path(__file__).parent / "web"
app.mount("/assets", StaticFiles(directory=web), name="assets")


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(web / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/api/sample")
def sample(contamination: float = .03):
    try:
        return analyze(make_sample(), RULES, contamination)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@app.get("/api/sample.csv")
def download_sample():
    return Response(make_sample().to_csv(index=False), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="dataguard-sample.csv"'})


@app.post("/api/analyze")
async def upload(request: Request, contamination: float = .03):
    if not 0 < contamination <= .5:
        raise HTTPException(400, "contamination must be greater than zero and at most 0.5.")
    # Bound streamed input rather than trusting Content-Length.
    parts = bytearray()
    async for chunk in request.stream():
        parts.extend(chunk)
        if len(parts) > MAX_BYTES:
            raise HTTPException(413, "CSV exceeds 10 MiB.")
    try:
        use_rules = request.headers.get("x-dataguard-rules")
        if use_rules and len(use_rules) > 8192:
            raise ValueError("Rules header exceeds 8 KiB.")
        rules = json.loads(use_rules) if use_rules else None
        return await run_in_threadpool(lambda: analyze(read_csv_bytes(bytes(parts)), rules, contamination))
    except (ValueError, TypeError, KeyError) as e:
        raise HTTPException(400, str(e)) from e
