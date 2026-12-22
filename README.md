# Water Intake Tracker

A lightweight water-intake tracker built with **FastAPI** and **AWS RDS (PostgreSQL)** using IAM database authentication.

## Features
- Track daily water intake and progress percentage against a daily goal.
- Browser UI served by FastAPI (`main.py`) with quick-add buttons and recent logs.
- Standalone interactive CLI (`app.py`).
- AWS RDS IAM token authentication via the AWS CLI.

## Project Structure
- `main.py` — FastAPI web app and embedded UI.
- `app.py` — Interactive command-line tracker.
- `init_db.py` — Creates the `users` and `intake_logs` PostgreSQL tables.
- `requirements.txt` — Python dependencies.

## Setup & Run

1. Create a virtual environment and install dependencies:

    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt

2. Initialize the database:

    export RDSHOST="<your-rds-endpoint>"
    export PGSSLMODE="require"

    DB_HOST="$RDSHOST" \
    DB_PORT="5432" \
    DB_NAME="postgres" \
    DB_USER="postgres" \
    DB_PASSWORD="$(aws rds generate-db-auth-token --hostname $RDSHOST --port 5432 --username postgres --region us-east-1)" \
    python3 init_db.py

3. Run the web app:

    uvicorn main:app --reload --port 8080

Open http://127.0.0.1:8080 in your browser.
