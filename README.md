# NILEA server

Needs Python 3.10 or newer.

## Run on Windows

Double-click `start_server.bat`, or run these in a terminal in this folder:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Check it at http://localhost:8000/docs

## Set your own passwords

Run `copy .env.example .env`, edit `.env`, then restart the server.

## Data

Products and photos are saved in `data/`. Back this folder up.
