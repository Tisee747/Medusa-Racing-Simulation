# Medusa Racing Simulation

The Medusa OpenSim racing simulation backend and companion LSL scripts. The FastAPI service records vehicle registration and checkpoint progress in MariaDB/MySQL, then produces a session leaderboard. The text scripts control the race, checkpoints, registration, nitro pad, countdown, and leaderboard objects in-world.

## Source map

- `main.py` — FastAPI routes for vehicle registration, racing stats, and leaderboard data.
- `RaceController.txt` — in-world race session controls.
- `CP.txt`, `CP_Finish.txt` — checkpoint event scripts.
- `Regist Vehicle.txt` — vehicle registration script.
- `Leaderboard.txt` — leaderboard display script.
- `Countdown.txt`, `NitroPad.txt` — supporting race mechanics.

## Configuration

Database settings are loaded from environment variables. Copy `.env.example` into your deployment configuration and provide the database password outside source control.

The OpenSim scripts use `https://your-racing-api.example.com` as a safe endpoint placeholder. Replace it with the HTTPS URL of the API deployment before installing the scripts in a region.

## Run

```bash
python -m pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

The service expects the `vehicle_registration` and `racing_stats` tables to exist in the configured database. Schema and credentials are deployment-specific and are not included.

