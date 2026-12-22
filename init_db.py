import os
import psycopg2

DB_HOST = os.getenv("DB_HOST", "YOUR_RDS_ENDPOINT")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "postgres")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "YOUR_DB_PASSWORD")

def init_database():
    conn = psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        connect_timeout=10
    )
    conn.autocommit = True

    with conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                daily_goal_ml INTEGER NOT NULL DEFAULT 2500,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS intake_logs (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                amount_ml INTEGER NOT NULL CHECK (amount_ml > 0),
                logged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

    conn.close()
    print("Connected to RDS and created tables successfully.")

if __name__ == "__main__":
    init_database()
