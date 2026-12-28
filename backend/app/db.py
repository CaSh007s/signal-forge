import os
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker, declarative_base
from dotenv import load_dotenv

# 1. Load Environment
BASE_DIR = Path(__file__).resolve().parent.parent
env_path = BASE_DIR / ".env"
load_dotenv(dotenv_path=env_path)

raw_database_url = os.getenv("DATABASE_URL")

if not raw_database_url:
    raise ValueError(f"❌ DATABASE_URL is missing! Checked: {env_path}")

database_url = make_url(raw_database_url)
# Use the PostgreSQL driver shipped with the backend across SQLAlchemy versions.
if database_url.drivername in {"postgresql", "postgresql+psycopg"}:
    database_url = database_url.set(drivername="postgresql+psycopg2")

# 2. Smart Connection Arguments
connect_args = {}
if database_url.get_backend_name() == "sqlite":
    # SQLite specific argument to allow multi-threaded access
    connect_args = {"check_same_thread": False}

# 3. Create Engine (Works for BOTH SQLite and Supabase now)
engine = create_engine(
    database_url,
    connect_args=connect_args
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
