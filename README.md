# Free Fire Replay to Video — Cloud Starter

This is an **MVP scaffold**, not a working replay renderer yet.

## Included
- Mobile-friendly upload page
- Free Fire version and output quality selection
- FastAPI upload endpoint with file-size/type checks
- SQLite job tracking and status polling
- Honest `waiting_for_worker` state
- Download endpoint that only serves a real MP4 after a worker marks a job complete
- Basic credit ledger endpoints (demo ledger; not production billing)

## Important limitations
This project does **not** launch Free Fire, import `.MReplay` files into the game, or record gameplay. A compatible licensed Android/cloud device, game build, replay-import workflow, and capture worker must be developed and tested separately. 4K is only a requested output setting here; it is not produced by this scaffold.

Rewarded-ad credits are not enabled. Do not grant credits based only on a browser callback. Production ads need a provider-supported server-side verification flow, anti-abuse controls, user authentication, and a cost model.

## Run locally
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS/Android Termux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
Open `http://127.0.0.1:8000`.

## API
- `POST /api/jobs` multipart fields: `replay`, `game_version`, `quality`, `fps`
- `GET /api/jobs/{job_id}`
- `GET /api/jobs/{job_id}/download` (only completed jobs)
- `GET /api/credits` (demo ledger)
- `POST /api/credits/demo-earn` (development only; remove before production)

## Production checklist
1. Add real authentication and per-user ownership checks.
2. Store uploads and outputs in private object storage.
3. Add a durable queue and worker lease/heartbeat.
4. Build and validate the Android replay playback/capture worker for each game version.
5. Verify MP4 codec, duration, resolution, frame rate, audio, and integrity before completion.
6. Add server-verified rewarded ads and fraud prevention.
7. Add quotas, rate limits, retention/deletion, monitoring, and cost controls.
8. Deploy behind HTTPS; never commit secrets.
