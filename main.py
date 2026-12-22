import os
import subprocess
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
import psycopg2

RDS_HOST = os.getenv(
    "RDSHOST",
    "database-1-instance-1.cmhum0csc4wy.us-east-1.rds.amazonaws.com",
)
RDS_REGION = os.getenv("RDS_REGION", "us-east-1")
DB_NAME = os.getenv("DB_NAME", "postgres")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PORT = os.getenv("DB_PORT", "5432")
DEFAULT_USER = "Nishant"

app = FastAPI(title="Water Intake Tracker")


def get_auth_token():
    result = subprocess.run(
        [
            "aws", "rds", "generate-db-auth-token",
            "--hostname", RDS_HOST,
            "--port", DB_PORT,
            "--username", DB_USER,
            "--region", RDS_REGION,
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def get_conn():
    return psycopg2.connect(
        host=RDS_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=get_auth_token(),
        sslmode="require",
        connect_timeout=10,
    )


def get_or_create_user(cur, name=DEFAULT_USER, daily_goal_ml=3000):
    cur.execute("SELECT id, name, daily_goal_ml FROM users WHERE name = %s;", (name,))
    user = cur.fetchone()
    if user:
        return user
    cur.execute(
        "INSERT INTO users (name, daily_goal_ml) VALUES (%s, %s) RETURNING id, name, daily_goal_ml;",
        (name, daily_goal_ml),
    )
    return cur.fetchone()


class WaterLogRequest(BaseModel):
    amount_ml: int = Field(..., gt=0, le=5000)


@app.get("/api/status")
def get_status():
    conn = get_conn()
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            user_id, name, daily_goal = get_or_create_user(cur)
            cur.execute(
                """
                SELECT COALESCE(SUM(amount_ml), 0)
                FROM intake_logs
                WHERE user_id = %s AND logged_at::date = CURRENT_DATE;
                """,
                (user_id,),
            )
            total_ml = cur.fetchone()[0]

            cur.execute(
                """
                SELECT amount_ml, logged_at
                FROM intake_logs
                WHERE user_id = %s
                ORDER BY logged_at DESC
                LIMIT 10;
                """,
                (user_id,),
            )
            logs = [
                {"amount_ml": row[0], "logged_at": row[1].strftime("%Y-%m-%d %H:%M:%S")}
                for row in cur.fetchall()
            ]
            pct = min(100, round((total_ml / daily_goal) * 100)) if daily_goal else 0
            return {
                "user": name,
                "daily_goal_ml": daily_goal,
                "total_ml": total_ml,
                "percentage": pct,
                "logs": logs,
            }
    finally:
        conn.close()


@app.post("/api/log")
def log_water(payload: WaterLogRequest):
    conn = get_conn()
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            user_id, _, _ = get_or_create_user(cur)
            cur.execute(
                "INSERT INTO intake_logs (user_id, amount_ml) VALUES (%s, %s);",
                (user_id, payload.amount_ml),
            )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()
    return get_status()


@app.get("/", response_class=HTMLResponse)
def index():
    return """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Water Intake Tracker</title>
  <style>
    * { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
    body { margin: 0; background: #0f172a; color: #e2e8f0; display: flex; justify-content: center; padding: 40px 16px; }
    .card { background: #1e293b; border-radius: 16px; padding: 28px; width: 100%; max-width: 440px; box-shadow: 0 20px 40px rgba(0,0,0,0.4); }
    h1 { margin: 0 0 4px; font-size: 24px; color: #38bdf8; }
    .sub { color: #94a3b8; font-size: 14px; margin-bottom: 24px; }
    .progress-wrap { background: #0f172a; border-radius: 999px; height: 22px; overflow: hidden; margin-bottom: 10px; }
    .progress-bar { background: linear-gradient(90deg, #0ea5e9, #38bdf8); height: 100%; width: 0%; transition: width 0.3s ease; }
    .stats { display: flex; justify-content: space-between; font-size: 15px; margin-bottom: 24px; }
    .quick-btns { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-bottom: 16px; }
    button { background: #0284c7; color: white; border: none; border-radius: 10px; padding: 12px; font-size: 14px; font-weight: 600; cursor: pointer; transition: background 0.2s; }
    button:hover { background: #0369a1; }
    .custom-row { display: flex; gap: 10px; margin-bottom: 24px; }
    input { flex: 1; background: #0f172a; border: 1px solid #334155; color: white; border-radius: 10px; padding: 10px 12px; font-size: 14px; }
    h2 { font-size: 15px; color: #94a3b8; margin: 0 0 10px; text-transform: uppercase; letter-spacing: 0.05em; }
    ul { list-style: none; padding: 0; margin: 0; }
    li { display: flex; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid #334155; font-size: 14px; }
    li:last-child { border-bottom: none; }
    .time { color: #94a3b8; font-size: 12px; }
  </style>
</head>
<body>
  <div class="card">
    <h1>Water Intake Tracker</h1>
    <div class="sub" id="userLabel">Loading from AWS RDS...</div>

    <div class="progress-wrap">
      <div class="progress-bar" id="progressBar"></div>
    </div>
    <div class="stats">
      <span id="totalText">0 / 3000 ml</span>
      <span id="pctText">0%</span>
    </div>

    <div class="quick-btns">
      <button onclick="logWater(250)">+ 250 ml</button>
      <button onclick="logWater(500)">+ 500 ml</button>
      <button onclick="logWater(750)">+ 750 ml</button>
    </div>

    <div class="custom-row">
      <input type="number" id="customAmount" placeholder="Custom ml" min="1" max="5000" />
      <button onclick="logCustom()">Add</button>
    </div>

    <h2>Recent Logs</h2>
    <ul id="logList"></ul>
  </div>

  <script>
    function render(data) {
      document.getElementById("userLabel").textContent = `${data.user} · Daily Goal: ${data.daily_goal_ml} ml`;
      document.getElementById("progressBar").style.width = `${data.percentage}%`;
      document.getElementById("totalText").textContent = `${data.total_ml} / ${data.daily_goal_ml} ml`;
      document.getElementById("pctText").textContent = `${data.percentage}%`;

      const list = document.getElementById("logList");
      list.innerHTML = "";
      if (!data.logs.length) {
        list.innerHTML = `<li style="color:#64748b;">No logs yet today.</li>`;
        return;
      }
      data.logs.forEach(item => {
        const li = document.createElement("li");
        li.innerHTML = `<span>+${item.amount_ml} ml</span><span class="time">${item.logged_at}</span>`;
        list.appendChild(li);
      });
    }

    async function loadStatus() {
      const res = await fetch("/api/status");
      const data = await res.json();
      render(data);
    }

    async function logWater(amount) {
      const res = await fetch("/api/log", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ amount_ml: amount })
      });
      const data = await res.json();
      render(data);
    }

    function logCustom() {
      const input = document.getElementById("customAmount");
      const val = parseInt(input.value, 10);
      if (val > 0) {
        logWater(val);
        input.value = "";
      }
    }

    loadStatus();
  </script>
</body>
</html>
"""
