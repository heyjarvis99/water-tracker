import os
import subprocess
import psycopg2

RDS_HOST = os.getenv(
    "RDSHOST",
    "database-1-instance-1.cmhum0csc4wy.us-east-1.rds.amazonaws.com",
)
RDS_REGION = os.getenv("RDS_REGION", "us-east-1")
DB_NAME = os.getenv("DB_NAME", "postgres")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PORT = os.getenv("DB_PORT", "5432")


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
    token = get_auth_token()
    return psycopg2.connect(
        host=RDS_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=token,
        sslmode="require",
        connect_timeout=10,
    )


def get_or_create_user(cur, name, daily_goal_ml=2500):
    cur.execute("SELECT id, name, daily_goal_ml FROM users WHERE name = %s;", (name,))
    user = cur.fetchone()
    if user:
        return user
    cur.execute(
        "INSERT INTO users (name, daily_goal_ml) VALUES (%s, %s) RETURNING id, name, daily_goal_ml;",
        (name, daily_goal_ml),
    )
    return cur.fetchone()


def log_water(cur, user_id, amount_ml):
    cur.execute(
        "INSERT INTO intake_logs (user_id, amount_ml) VALUES (%s, %s);",
        (user_id, amount_ml),
    )


def today_progress(cur, user_id, daily_goal_ml):
    cur.execute(
        """
        SELECT COALESCE(SUM(amount_ml), 0)
        FROM intake_logs
        WHERE user_id = %s AND logged_at::date = CURRENT_DATE;
        """,
        (user_id,),
    )
    total = cur.fetchone()[0]
    pct = min(100, round((total / daily_goal_ml) * 100)) if daily_goal_ml else 0
    return total, pct


def recent_logs(cur, user_id, limit=5):
    cur.execute(
        """
        SELECT amount_ml, logged_at
        FROM intake_logs
        WHERE user_id = %s
        ORDER BY logged_at DESC
        LIMIT %s;
        """,
        (user_id, limit),
    )
    return cur.fetchall()


def main():
    name = input("Enter your name: ").strip() or "Nishant"
    goal_input = input("Daily water goal in ml (press Enter for 2500): ").strip()
    daily_goal = int(goal_input) if goal_input.isdigit() else 2500

    conn = get_conn()
    conn.autocommit = True

    try:
        with conn.cursor() as cur:
            user_id, user_name, user_goal = get_or_create_user(cur, name, daily_goal)
            print(f"\nWelcome, {user_name}! Daily goal: {user_goal} ml")

            while True:
                print("\n--- Water Intake Tracker ---")
                print("1. Log water intake")
                print("2. View today's progress")
                print("3. View recent logs")
                print("4. Exit")
                choice = input("Choose an option (1-4): ").strip()

                if choice == "1":
                    amt = input("Amount in ml (e.g., 250, 500): ").strip()
                    if amt.isdigit() and int(amt) > 0:
                        log_water(cur, user_id, int(amt))
                        total, pct = today_progress(cur, user_id, user_goal)
                        print(f"Logged {amt} ml. Today's total: {total}/{user_goal} ml ({pct}%)")
                    else:
                        print("Please enter a valid positive number.")
                elif choice == "2":
                    total, pct = today_progress(cur, user_id, user_goal)
                    print(f"Today's intake: {total} ml / {user_goal} ml ({pct}%)")
                elif choice == "3":
                    logs = recent_logs(cur, user_id)
                    if not logs:
                        print("No logs yet.")
                    else:
                        for amount, ts in logs:
                            print(f" - {amount} ml at {ts.strftime('%Y-%m-%d %H:%M:%S')}")
                elif choice == "4":
                    print("Stay hydrated!")
                    break
                else:
                    print("Invalid option. Enter 1-4.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
