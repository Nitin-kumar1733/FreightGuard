import time
import sys
from sqlalchemy import create_engine, text
from app.config import settings

max_retries = 30
retry_interval = 2

print(f"Waiting for database at {settings.DATABASE_URL.split('@')[-1]}...")

for attempt in range(max_retries):
    try:
        engine = create_engine(settings.DATABASE_URL)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print("Database is ready!")
        sys.exit(0)
    except Exception as e:
        print(f"Attempt {attempt + 1}/{max_retries}: Database not ready yet - {e}")
        time.sleep(retry_interval)

print("Database failed to become ready in time")
sys.exit(1)
