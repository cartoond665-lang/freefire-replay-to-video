from __future__ import annotations

import json
import os
import shutil
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

BASE = Path(__file__).resolve().parent.parent
DATA = Path(os.getenv("DATA_DIR", BASE / "data"))
UPLOADS = DATA / "uploads"
OUTPUTS = DATA / "outputs"
DB = DATA / "app.sqlite3"
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(100 * 1024 * 1024)))
ALLOWED_SUFFIXES = {".mreplay", ".bin"}

for directory in (DATA, UPLOADS, OUTPUTS):
    directory.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Free Fire Replay to Video API", version="0.1.0")
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    return db


def init_db():
    with connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY, filename TEXT NOT NULL, stored_path TEXT NOT NULL,
            game_version TEXT NOT NULL, quality TEXT NOT NULL, fps INTEGER NOT NULL,
            status TEXT NOT NULL, created_at TEXT NOT NULL, output_path TEXT,
            error TEXT
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS credit_ledger (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_key TEXT NOT NULL,
            amount INTEGER NOT NULL, reason TEXT NOT NULL, created_at TEXT NOT NULL
        )""")


init_db()


@app.get("/", response_class=HTMLResponse)
def home():
    return (BASE / "static" / "index.html").read_text(encoding="utf-8")


@app.get("/api/health")
def health():
    return {"ok": True, "service": "replay-converter-starter", "renderer_ready": False}


@app.post("/api/jobs")
async def create_job(
    replay: UploadFile = File(...),
    game_version: str = Form(...),
    quality: str = Form("4k"),
    fps: int = Form(60),
):
    suffix = Path(replay.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(400, "Please upload an .MReplay or .bin file.")
    if quality not in {"1080p", "1440p", "4k"}:
        raise HTTPException(400, "Unsupported quality option.")
    if fps not in {30, 60}:
        raise HTTPException(400, "FPS must be 30 or 60.")
    if not game_version.strip() or len(game_version) > 32:
        raise HTTPException(400, "Please select a valid game version.")

    job_id = uuid.uuid4().hex
    target = UPLOADS / f"{job_id}{suffix}"
    size = 0
    try:
        with target.open("wb") as out:
            while chunk := await replay.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "Replay file is larger than the upload limit.")
                out.write(chunk)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    finally:
        await replay.close()

    if size == 0:
        target.unlink(missing_ok=True)
        raise HTTPException(400, "The uploaded file is empty.")

    with connect() as db:
        db.execute(
            """INSERT INTO jobs
            (id, filename, stored_path, game_version, quality, fps, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (job_id, replay.filename or target.name, str(target), game_version,
             quality, fps, "waiting_for_worker", now()),
        )
    return {
        "job_id": job_id,
        "status": "waiting_for_worker",
        "message": "Upload saved. A real Free Fire playback/capture worker is not connected yet.",
    }


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    with connect() as db:
        row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Job not found.")
    return {
        "job_id": row["id"], "filename": row["filename"],
        "game_version": row["game_version"], "quality": row["quality"],
        "fps": row["fps"], "status": row["status"],
        "created_at": row["created_at"], "error": row["error"],
        "download_url": f"/api/jobs/{job_id}/download" if row["status"] == "completed" else None,
    }


@app.get("/api/jobs/{job_id}/download")
def download_job(job_id: str):
    with connect() as db:
        row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Job not found.")
    path = Path(row["output_path"]) if row["output_path"] else None
    if row["status"] != "completed" or not path or not path.is_file() or path.suffix.lower() != ".mp4":
        raise HTTPException(409, "MP4 is not ready. No fake or placeholder download is provided.")
    return FileResponse(path, media_type="video/mp4", filename=f"replay-{job_id}.mp4")


@app.get("/api/credits")
def credits():
    # Single demo wallet only. Production must use authenticated user IDs.
    with connect() as db:
        rows = db.execute(
            "SELECT amount, reason, created_at FROM credit_ledger WHERE user_key='demo' ORDER BY id DESC LIMIT 20"
        ).fetchall()
    balance = sum(r["amount"] for r in rows)
    return {"mode": "demo_only", "balance": balance, "ledger": [dict(r) for r in rows]}


@app.post("/api/credits/demo-earn")
def demo_earn():
    # Development-only route. Never expose as an ad reward endpoint in production.
    if os.getenv("ENABLE_DEMO_CREDITS", "false").lower() != "true":
        raise HTTPException(403, "Demo credits are disabled.")
    with connect() as db:
        db.execute(
            "INSERT INTO credit_ledger(user_key, amount, reason, created_at) VALUES('demo', 1, 'development_test', ?)",
            (now(),),
        )
    return {"ok": True, "warning": "Development test credit only; not an ad reward."}


# Worker integration is intentionally not exposed publicly in this starter.
# Before adding it, require private network/authentication, signed worker credentials,
# job leases, MP4 validation, and strict output path containment.
