import sqlite3
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
DB_PATH = DATA_DIR / "customer_ops.db"
SEED_PATH = DATA_DIR / "seed.sql"


def init_db() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not SEED_PATH.exists():
        raise FileNotFoundError(f"Seed file not found: {SEED_PATH}")

    with sqlite3.connect(DB_PATH) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(SEED_PATH.read_text(encoding="utf-8"))

    print(f"Initialized database: {DB_PATH}")


if __name__ == "__main__":
    init_db()

